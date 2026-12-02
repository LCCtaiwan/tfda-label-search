from contextlib import redirect_stdout
from datetime import date, datetime, timedelta
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError

from tools.inserts.tfda_structured import ResponseTooLargeError
from tools.pipeline.fetch_updates import UpdateBatchError, fetch_date_xml
from tools.pipeline.state_manifest import summarize_backfill, validate_downloaded_documents
from tools.pipeline.static_release import active_catalog
from tools.pipeline.sync_structured import IncrementalAuthorizationError, sync_structured
from tools.sources import official

ROOT = Path(__file__).resolve().parents[1]
LICENSES = ROOT / "tests/fixtures/pipeline_sources/licenses.raw"
XML = (ROOT / "tests/fixtures/structured-51123456.xml").read_bytes()
EMPTY = b"<ROOTDOCUMENT></ROOTDOCUMENT>"
NUMBER = "衛部藥製字第123456號"


class DateBackfillTests(unittest.TestCase):
    def run_sync(self, output, **kwargs):
        options = dict(fetch_mode="date_backfill", backfill_start_date=date(2026, 9, 1),
                       max_backfill_windows=1, request_delay=0, allow_incremental=True,
                       through_date=date(2026, 9, 15), fetch_incremental=lambda _: XML,
                       fetch_initial=lambda _: self.fail("date_backfill must not query per license"))
        options.update(kwargs)
        return sync_structured(LICENSES, output, **options)

    def test_windows_resume_complete_unseen_and_switch_to_incremental_only(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            calls = []
            def fetch(query):
                calls.append((query.start_date, query.end_date))
                return XML if len(calls) == 1 else EMPTY
            with patch("tools.pipeline.fetch_structured.optional_priority", side_effect=AssertionError("formulary must not run")):
                first = self.run_sync(output, fetch_incremental=fetch)
                state = json.loads((output / "state.json").read_text())
                self.assertFalse(first["backfill"]["complete"])
                self.assertEqual(len(state["items"]), 1)  # No premature no_document.
                second = self.run_sync(output, backfill_start_date=None, fetch_incremental=fetch,
                                       through_date=date(2026, 9, 20), max_backfill_windows=30)
                self.assertTrue(second["backfill"]["complete"])
                backfill = json.loads((output / "backfill-state.json").read_text())
                self.assertEqual(backfill["closed_through_date"], "2026-09-15")
                self.assertEqual(backfill["next_date"], "2026-09-16")
                state = json.loads((output / "state.json").read_text())
                self.assertEqual(state["items"][NUMBER]["status"], "downloaded")
                self.assertEqual(state["items"]["衛署藥製字第016162號"]["status"], "no_document")
                self.assertTrue(summarize_backfill(output / "backfill-state.json", state)["backfill_complete"])
                active = active_catalog(official.build_bundle("licenses", LICENSES.read_bytes(), allow_small=True))
                validate_downloaded_documents(output, state, active)
                third = self.run_sync(output, fetch_mode="per_license", scheduled=True, through_date=date(2026, 9, 20), fetch_incremental=fetch)
            self.assertEqual(third["phase"], "incremental")
            self.assertEqual(calls, [(f"2026-09-{day:02}", f"2026-09-{day:02}") for day in range(1, 21)])  # 每週排程最多 8 天，追到 through_date
            self.assertEqual(first["backfill"]["window_results"][0]["response_bytes"], len(XML))


    @patch("tools.pipeline.fetch_updates.time.sleep")
    def test_failed_day_is_recorded_and_next_day_completes_with_pending_licenses(self, sleep):
        for error in (TimeoutError("slow"), URLError(TimeoutError("slow")),
                      HTTPError("https://mcp.fda.gov.tw", 503, "busy", {}, None),
                      b"<html>server error</html>"):
            with self.subTest(error=error), tempfile.TemporaryDirectory() as directory:
                output = Path(directory)
                calls = []
                def fetch(query):
                    calls.append(query.start_date)
                    if query.start_date == "2026-09-02":
                        if isinstance(error, bytes):
                            return error
                        raise error
                    return XML if query.start_date == "2026-09-01" else EMPTY
                result = self.run_sync(output, max_backfill_windows=30,
                                       through_date=date(2026, 9, 3), fetch_incremental=fetch)["backfill"]
                state = json.loads((output / "backfill-state.json").read_text())
                self.assertEqual(calls, ["2026-09-01"] + ["2026-09-02"] * 3 + ["2026-09-03"])
                self.assertEqual(state["next_date"], "2026-09-04")
                self.assertNotIn("last_error", state)
                failed = state["unretrievable_days"][0]
                self.assertEqual(failed["date"], "2026-09-02")
                self.assertEqual(failed["attempts"], 3)
                self.assertTrue(failed["error"])
                self.assertIsNotNone(datetime.fromisoformat(failed["last_tried_at"]).tzinfo)
                self.assertEqual(result["unretrievable_day_count"], 1)
                self.assertEqual(result["pending_per_license_licenses"], 1)
                items = json.loads((output / "state.json").read_text())["items"]
                self.assertEqual(items[NUMBER]["status"], "downloaded")
                self.assertEqual(items["衛署藥製字第016162號"]["status"], "pending_per_license")
                self.assertNotIn("no_document", {item["status"] for item in items.values()})

    @patch("tools.pipeline.fetch_updates.time.sleep")
    def test_scheduled_run_updates_then_checks_pending_and_stops_when_none_remain(self, sleep):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            self.run_sync(output, through_date=date(2026, 9, 1),
                          fetch_incremental=lambda _: b"<html>busy</html>")
            calls = []
            def targeted(query):
                calls.append(("license", query.license_code))
                return EMPTY
            def daily(query):
                calls.append(("date", query.start_date))
                return EMPTY
            with patch("tools.pipeline.sync_structured.RateLimiter") as limiter, \
                 patch("tools.pipeline.fetch_structured.optional_priority", side_effect=lambda pending, *_: pending):
                result = self.run_sync(output, scheduled=True, fetch_mode="per_license",
                                      max_initial_items=1, max_update_windows=1,
                                      through_date=date(2026, 9, 10), fetch_incremental=daily,
                                      fetch_initial=targeted)
                self.assertEqual(result["incremental"]["windows"], 8)  # 每週排程上限 8 天
                self.assertEqual(result["per_license"]["attempted"], 2)  # Scheduled limit is 500, not manual 1.
                self.assertEqual(limiter.return_value.wait.call_count, 10)  # Shared across phase boundary.
            self.assertEqual([kind for kind, _ in calls], ["date"] * 8 + ["license"] * 2)
            self.assertEqual(calls[:8], [("date", f"2026-09-{day:02}") for day in range(2, 10)])
            result = self.run_sync(output, scheduled=True, fetch_mode="per_license",
                                  through_date=date(2026, 9, 10), fetch_incremental=daily,
                                  fetch_initial=lambda _: self.fail("No pending licenses remain"))
            self.assertNotIn("per_license", result)

    @patch("tools.pipeline.fetch_updates.time.sleep")
    def test_retry_failed_days_queries_once_removes_success_and_preserves_cursors(self, sleep):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            self.run_sync(output, max_backfill_windows=30, through_date=date(2026, 9, 3),
                          fetch_incremental=lambda q: EMPTY if q.start_date == "2026-09-02" else b"<html>busy</html>")
            before = json.loads((output / "backfill-state.json").read_text())
            updates = (output / "updates-state.json").read_bytes()
            calls = []
            def retry(query):
                calls.append(query.start_date)
                return XML if query.start_date == "2026-09-01" else b"<html>still busy</html>"
            sleep.reset_mock()
            result = self.run_sync(output, fetch_mode="retry_failed_days", fetch_incremental=retry)
            sleep.assert_not_called()
            self.assertEqual(result["phase"], "retry_failed_days")
            self.assertEqual(calls, ["2026-09-01", "2026-09-03"])
            after = json.loads((output / "backfill-state.json").read_text())
            self.assertEqual(after["next_date"], before["next_date"])
            self.assertEqual(after["last_completed_window"], before["last_completed_window"])
            self.assertEqual((output / "updates-state.json").read_bytes(), updates)
            self.assertEqual([item["date"] for item in after["unretrievable_days"]], ["2026-09-03"])
            self.assertEqual(after["unretrievable_days"][0]["attempts"], 1)
            self.assertEqual(json.loads((output / "state.json").read_text())["items"][NUMBER]["status"], "downloaded")
            self.run_sync(output, fetch_mode="retry_failed_days", fetch_incremental=lambda _: EMPTY)
            after = json.loads((output / "backfill-state.json").read_text())
            self.assertEqual(after["unretrievable_days"], [])
            # Retried empty dates do not silently classify pending licenses as absent.
            self.assertEqual(json.loads((output / "state.json").read_text())["items"]["衛署藥製字第016162號"]["status"], "pending_per_license")
            self.run_sync(output, fetch_mode="retry_failed_days", fetch_incremental=lambda _: self.fail("no failed days"))
            for options in ({"allow_incremental": False}, {"scheduled": True}):
                with self.assertRaises((IncrementalAuthorizationError, ValueError)):
                    self.run_sync(output, fetch_mode="retry_failed_days", **options)

    @patch("tools.pipeline.fetch_updates.time.sleep")
    def test_consecutive_failure_limit_survives_batches_and_retry_can_resolve_it(self, sleep):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            for _ in range(4):
                self.run_sync(output, fetch_incremental=lambda _: b"<html>busy</html>")
            with self.assertRaises(UpdateBatchError) as caught:
                self.run_sync(output, fetch_incremental=lambda _: b"<html>busy</html>")
            self.assertEqual(caught.exception.progress["windows"], 0)
            state = json.loads((output / "backfill-state.json").read_text())
            self.assertEqual(state["consecutive_server_failures"], 5)
            self.assertEqual(state["next_date"], "2026-09-06")
            self.assertEqual(len(state["unretrievable_days"]), 5)
            self.run_sync(output, fetch_mode="retry_failed_days", fetch_incremental=lambda _: EMPTY)
            state = json.loads((output / "backfill-state.json").read_text())
            self.assertEqual(state["unretrievable_days"], [])
            self.assertEqual(state["consecutive_server_failures"], 0)
            self.assertNotIn("last_error", state)
            self.assertFalse(state["complete"])
            self.run_sync(output, fetch_incremental=lambda _: EMPTY)
            self.assertEqual(json.loads((output / "backfill-state.json").read_text())["next_date"], "2026-09-07")

    @patch("tools.pipeline.fetch_updates.time.sleep")
    def test_non_server_failure_still_stops_without_skipping_day(self, sleep):
        for error in (ValueError("bad parse"), HTTPError("https://mcp.fda.gov.tw", 403, "denied", {}, None)):
            with self.subTest(error=error), tempfile.TemporaryDirectory() as directory:
                output = Path(directory)
                calls = []
                def fetch(query):
                    calls.append(query.start_date)
                    if len(calls) == 1:
                        return EMPTY
                    raise error
                with self.assertRaises(UpdateBatchError):
                    self.run_sync(output, max_backfill_windows=30, fetch_incremental=fetch)
                state = json.loads((output / "backfill-state.json").read_text())
                self.assertEqual(calls, ["2026-09-01", "2026-09-02"])
                self.assertEqual(state["next_date"], "2026-09-02")
                self.assertFalse(state.get("unretrievable_days"))

    def test_authorization_start_and_batch_limits_fail_before_requests(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            forbidden = lambda _: self.fail("must not request")
            with self.assertRaises(IncrementalAuthorizationError):
                self.run_sync(output, allow_incremental=False, fetch_incremental=forbidden)
            for options in ({"backfill_start_date": None}, {"backfill_start_date": date(2099, 1, 1)},
                            *({"max_backfill_windows": n} for n in (0, 2, 10, 50, 200, 400, 601))):
                with self.assertRaises(ValueError):
                    self.run_sync(output, fetch_incremental=forbidden, **options)
            self.assertFalse((output / "backfill-state.json").exists())

    @patch("tools.pipeline.fetch_updates.time.sleep")
    def test_failed_second_window_retains_cursor_and_error_for_safe_retry(self, sleep):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            count = 0
            def failing(query):
                nonlocal count
                count += 1
                if query.start_date >= "2026-09-02":
                    raise TimeoutError("test timeout")
                return XML
            with self.assertRaisesRegex(UpdateBatchError, "test timeout") as caught:
                self.run_sync(output, max_backfill_windows=30, fetch_incremental=failing)
            self.assertEqual(caught.exception.progress["windows"], 1)
            state = json.loads((output / "backfill-state.json").read_text())
            self.assertEqual(state["next_date"], "2026-09-07")
            self.assertEqual(len(state["unretrievable_days"]), 5)
            self.assertEqual(state["last_error"]["category"], "TimeoutError")
            self.assertFalse((output / "updates-state.json").exists())
            self.run_sync(output, backfill_start_date=None, fetch_incremental=lambda _: EMPTY)
            self.assertNotIn("last_error", json.loads((output / "backfill-state.json").read_text()))

    @patch("tools.pipeline.fetch_updates.time.sleep")
    def test_timeout_and_5xx_retry_success_without_duplicate_windows(self, sleep):
        for error in (TimeoutError("slow"), URLError(TimeoutError("slow")),
                      HTTPError("https://mcp.fda.gov.tw", 503, "busy", {"Retry-After": "5"}, None),
                      HTTPError("https://mcp.fda.gov.tw", 501, "busy", {}, None)):
            with self.subTest(error=error), tempfile.TemporaryDirectory() as directory:
                fetch = unittest.mock.Mock(side_effect=[error, XML])
                with patch("tools.pipeline.fetch_updates.RateLimiter") as limiter:
                    report = self.run_sync(Path(directory), fetch_incremental=fetch)
                self.assertEqual(fetch.call_count, 2)
                self.assertEqual(limiter.return_value.wait.call_count, 2)
                self.assertEqual(report["backfill"]["windows"], 1)
                self.assertEqual(report["backfill"]["documents"], 1)
        self.assertTrue(all(call.args[0] >= 2 for call in sleep.call_args_list))
        # Production transport makes one attempt; the coordinator owns the three
        # attempts, so retries cannot multiply into nine requests per window.
        with patch("tools.pipeline.fetch_updates.fetch_xml", return_value=EMPTY) as transport:
            query = unittest.mock.Mock()
            self.assertEqual(fetch_date_xml(query), EMPTY)
            transport.assert_called_once_with(query, attempts=1)

    @patch("tools.pipeline.fetch_updates.time.sleep")
    def test_daily_html_failure_retries_then_keeps_157_completed_days(self, sleep):
        for html in (b"<!DOCTYPE html><html>server error</html>", b"\xef\xbb\xbf<html>error</html>"):
            calls = []
            start = date(2022, 4, 30) - timedelta(days=157)
            def fetch(query):
                calls.append((query.start_date, query.end_date))
                return EMPTY if query.start_date < "2022-04-30" else html
            with self.subTest(html=html), tempfile.TemporaryDirectory() as directory, redirect_stdout(io.StringIO()):
                output = Path(directory)
                sleep.reset_mock()
                with self.assertRaisesRegex(UpdateBatchError, "HTML 錯誤頁") as caught:
                    self.run_sync(output, max_backfill_windows=300, backfill_start_date=start,
                                  through_date=date(2022, 5, 31), fetch_incremental=fetch)
                state = json.loads((output / "backfill-state.json").read_text())
                self.assertEqual(caught.exception.progress["windows"], 157)
                self.assertEqual(state["next_date"], "2022-05-05")
                self.assertEqual(state["last_completed_window"]["end"], "2022-04-29")
                self.assertEqual(state["last_error"]["category"], "TFDAServerError")
                self.assertEqual(len(calls), 172)
                self.assertEqual(len(state["unretrievable_days"]), 5)
                self.assertTrue(all(a == b for a, b in calls))
                self.assertEqual(calls[-3:], [("2022-05-04", "2022-05-04")] * 3)
                self.assertEqual([c.args[0] for c in sleep.call_args_list], [2, 4] * 5)

    @patch("tools.pipeline.fetch_updates.time.sleep")
    def test_html_page_can_recover_without_duplicate_saves(self, sleep):
        fetch = unittest.mock.Mock(side_effect=[b"<HTML>busy</HTML>", XML])
        with tempfile.TemporaryDirectory() as directory:
            result = self.run_sync(Path(directory), fetch_incremental=fetch)["backfill"]
        self.assertEqual(fetch.call_count, 2)
        self.assertEqual(result["windows"], 1)
        self.assertEqual(result["documents"], 1)
        self.assertEqual(result["next_date"], "2026-09-02")

    def test_explicit_skip_is_forward_only_manual_incomplete_and_recorded(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            self.run_sync(output, through_date=date(2026, 10, 15))
            for target in (date(2026, 9, 1), date(2026, 9, 2), date(2026, 10, 16)):
                before = (output / "backfill-state.json").read_bytes()
                with self.assertRaisesRegex(ValueError, "只能向前"):
                    self.run_sync(output, backfill_skip_to_date=target,
                                  fetch_incremental=lambda _: self.fail("must not request"))
                self.assertEqual((output / "backfill-state.json").read_bytes(), before)
            log = io.StringIO()
            with redirect_stdout(log):
                report = self.run_sync(output, backfill_skip_to_date=date(2026, 10, 1))
            state = json.loads((output / "backfill-state.json").read_text())
            self.assertEqual(state["next_date"], "2026-10-02")
            self.assertEqual(state["cursor_skips"][-1]["from_date"], "2026-09-02")
            self.assertEqual(state["cursor_skips"][-1]["to_date"], "2026-10-01")
            self.assertEqual(report["backfill"]["cursor_skip"], state["cursor_skips"][-1])
            self.assertIn('"backfill_cursor_skip"', log.getvalue())
            for options in ({"scheduled": True}, {"fetch_mode": "per_license"}):
                with self.assertRaisesRegex(ValueError, "只允許手動"):
                    self.run_sync(output, backfill_skip_to_date=date(2026, 10, 12), **options)
            self.run_sync(output, max_backfill_windows=30)
            with self.assertRaisesRegex(ValueError, "只允許手動"):
                self.run_sync(output, backfill_skip_to_date=date(2026, 10, 16))

    def test_600_days_are_allowed(self):
        for limit in (1, 30, 100, 300, 600):
            with self.subTest(limit=limit), tempfile.TemporaryDirectory() as directory, redirect_stdout(io.StringIO()):
                report = self.run_sync(Path(directory), max_backfill_windows=limit,
                                       backfill_start_date=date(2010, 1, 1), fetch_incremental=lambda _: EMPTY)
                self.assertEqual(report["backfill"]["windows"], limit)

    @patch("tools.pipeline.fetch_updates.time.sleep")
    def test_oversize_day_is_recorded_once_and_next_day_completes(self, sleep):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            fetch = unittest.mock.Mock(side_effect=[
                ResponseTooLargeError("TFDA API 回應超過 256 MiB 上限"), XML,
            ])
            result = self.run_sync(output, backfill_start_date=date(2026, 4, 6),
                                   through_date=date(2026, 4, 7), max_backfill_windows=30,
                                   fetch_incremental=fetch)["backfill"]
            self.assertEqual([(call.args[0].start_date, call.args[0].end_date)
                              for call in fetch.call_args_list],
                             [("2026-04-06", "2026-04-06"), ("2026-04-07", "2026-04-07")])
            sleep.assert_not_called()
            state = json.loads((output / "backfill-state.json").read_text())
            self.assertEqual(state["next_date"], "2026-04-08")
            self.assertTrue(state["complete"])
            self.assertNotIn("last_error", state)
            self.assertEqual(len(state["unretrievable_days"]), 1)
            failed = state["unretrievable_days"][0]
            self.assertEqual(failed["date"], "2026-04-06")
            self.assertEqual(failed["attempts"], 1)
            self.assertIn("ResponseTooLargeError", failed["error"])
            self.assertEqual(result["unretrievable_days"], [failed])
            self.assertEqual(result["windows"], 1)
            self.assertEqual(result["unretrievable_day_count"], 1)
            self.assertEqual(result["pending_per_license_licenses"], 1)
            items = json.loads((output / "state.json").read_text())["items"]
            self.assertEqual(items[NUMBER]["status"], "downloaded")
            self.assertEqual(items["衛署藥製字第016162號"]["status"], "pending_per_license")

    def test_300_days_are_bounded_spaced_and_logged_even_when_empty(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            log = io.StringIO()
            with patch("tools.pipeline.fetch_updates.RateLimiter") as limiter, redirect_stdout(log):
                report = self.run_sync(output, max_backfill_windows=300, request_delay=2,
                                       backfill_start_date=date(2020, 1, 1), fetch_incremental=lambda _: EMPTY)
            limiter.assert_called_once_with(2)
            self.assertEqual(limiter.return_value.wait.call_count, 300)
            result = report["backfill"]
            self.assertEqual(result["windows"], 300)
            self.assertEqual(result["response_bytes"], 300 * len(EMPTY))
            self.assertEqual(len(log.getvalue().splitlines()), 300)
            self.assertFalse(result["complete"])

    def test_older_window_keeps_newest_known_document_and_ignores_inactive(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            self.run_sync(output)
            path = output / "documents/51/51123456.json"
            doc = json.loads(path.read_text())
            doc["documents"][0].update(approved_at="2099-01-01", version="99")
            path.write_text(json.dumps(doc))
            inactive = XML.replace("衛部藥製字第123456號".encode(), "衛部藥製字第999999號".encode())
            self.run_sync(output, fetch_incremental=lambda _: XML.replace(b"</ROOTDOCUMENT>", inactive.split(b"<ROOTDOCUMENT>", 1)[1]))
            self.assertEqual(json.loads(path.read_text())["documents"][0]["version"], "99")
            self.assertEqual(len(list((output / "documents").rglob("*.json"))), 1)

    def test_manual_per_license_fallback_still_processes_pending_licenses_after_backfill(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            self.run_sync(output, max_backfill_windows=30)
            path = output / "state.json"
            state = json.loads(path.read_text())
            state["items"].pop("衛署藥製字第016162號")
            path.write_text(json.dumps(state))
            calls = []
            def targeted(query):
                calls.append(query.license_code)
                return (ROOT / "tests/fixtures" / f"structured-{query.license_code}.xml").read_bytes()
            report = self.run_sync(output, fetch_mode="per_license", fetch_initial=targeted)
            self.assertEqual(report["phase"], "initial_complete")
            self.assertEqual(calls, ["01016162"])

    def test_invalid_backfill_dates_and_corrupt_cursor_stop_before_api_calls(self):
        from tools.pipeline.sync_structured import backfill_date
        from argparse import ArgumentTypeError
        for value in ("20260901", "2026-02-30", "2026-9-01", "$(command)"):
            with self.assertRaises(ArgumentTypeError):
                backfill_date(value)
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            self.run_sync(output)
            path = output / "backfill-state.json"
            state = json.loads(path.read_text())
            state["next_date"] = "2026-08-01"
            path.write_text(json.dumps(state))
            with self.assertRaisesRegex(UpdateBatchError, "游標錯誤"):
                self.run_sync(output, fetch_incremental=lambda _: self.fail("must not request"))

    def test_resume_rejects_changed_start_and_completed_cursor_loss(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            self.run_sync(output)
            with self.assertRaisesRegex(UpdateBatchError, "起始日"):
                self.run_sync(output, backfill_start_date=date(2026, 8, 1))
            self.run_sync(output, max_backfill_windows=30)
            with self.assertRaises(IncrementalAuthorizationError):
                self.run_sync(output, allow_incremental=False)
            (output / "updates-state.json").unlink()
            for mode in ("date_backfill", "per_license"):
                with self.assertRaisesRegex(ValueError, "增量游標遺失"):
                    self.run_sync(output, fetch_mode=mode)


if __name__ == "__main__":
    unittest.main()
