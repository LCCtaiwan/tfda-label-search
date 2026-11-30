from contextlib import redirect_stdout
from datetime import date
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError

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
                                       through_date=date(2026, 9, 20))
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
            self.assertEqual(calls, [("2026-09-01", "2026-09-10"),
                                     ("2026-09-11", "2026-09-15"), ("2026-09-16", "2026-09-20")])
            self.assertEqual(first["backfill"]["window_results"][0]["response_bytes"], len(XML))

    def test_authorization_start_and_batch_limits_fail_before_requests(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            forbidden = lambda _: self.fail("must not request")
            with self.assertRaises(IncrementalAuthorizationError):
                self.run_sync(output, allow_incremental=False, fetch_incremental=forbidden)
            for options in ({"backfill_start_date": None}, {"backfill_start_date": date(2099, 1, 1)},
                            {"max_backfill_windows": 2}, {"max_backfill_windows": 201}):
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
                if query.start_date >= "2026-09-11":
                    raise TimeoutError("test timeout")
                return XML
            with self.assertRaisesRegex(UpdateBatchError, "test timeout") as caught:
                self.run_sync(output, max_backfill_windows=10, fetch_incremental=failing)
            self.assertEqual(caught.exception.progress["windows"], 1)
            state = json.loads((output / "backfill-state.json").read_text())
            self.assertEqual(state["next_date"], "2026-09-11")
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
    def test_persistent_timeout_splits_to_five_then_one_day_without_gaps(self, sleep):
        calls = []
        def fetch(query):
            calls.append((query.start_date, query.end_date))
            start, end = date.fromisoformat(query.start_date), date.fromisoformat(query.end_date)
            if (end - start).days > 0 and start.day <= 5:
                raise TimeoutError("split me")
            return XML
        with tempfile.TemporaryDirectory() as directory:
            log = io.StringIO()
            with redirect_stdout(log), patch("tools.pipeline.fetch_updates.RateLimiter") as limiter:
                result = self.run_sync(Path(directory), fetch_incremental=fetch)["backfill"]
            self.assertEqual(result["windows"], 6)
            self.assertEqual(result["next_date"], "2026-09-11")
            self.assertEqual(calls[:3], [("2026-09-01", "2026-09-10")] * 3)
            self.assertEqual(calls[3:6], [("2026-09-01", "2026-09-05")] * 3)
            self.assertEqual(calls[6:], [(f"2026-09-0{i}", f"2026-09-0{i}") for i in range(1, 6)]
                             + [("2026-09-06", "2026-09-10")])
            self.assertEqual(limiter.return_value.wait.call_count, len(calls))
            for line in log.getvalue().splitlines():
                entry = json.loads(line).get("date_window")
                if entry:
                    self.assertIn("documents", entry)
                    self.assertIn("response_bytes", entry)
                    self.assertGreaterEqual(entry["elapsed_seconds"], 0)

    @patch("tools.pipeline.fetch_updates.time.sleep")
    def test_real_run_failure_keeps_all_157_completed_empty_windows(self, sleep):
        failed_calls = []
        def fetch(query):
            if query.start_date >= "2022-04-30":
                failed_calls.append((query.start_date, query.end_date))
                raise TimeoutError("The read operation timed out")
            return EMPTY
        with tempfile.TemporaryDirectory() as directory, redirect_stdout(io.StringIO()):
            output = Path(directory)
            with self.assertRaises(UpdateBatchError) as caught:
                self.run_sync(output, max_backfill_windows=200, backfill_start_date=date(2018, 1, 11),
                              through_date=date(2022, 5, 31), fetch_incremental=fetch)
            state = json.loads((output / "backfill-state.json").read_text())
            self.assertEqual(caught.exception.progress["windows"], 157)
            self.assertEqual(state["next_date"], "2022-04-30")
            self.assertEqual(state["last_completed_window"]["end"], "2022-04-29")
            self.assertEqual(failed_calls, [("2022-04-30", "2022-05-09")] * 3
                             + [("2022-04-30", "2022-05-04")] * 3
                             + [("2022-04-30", "2022-04-30")] * 3)

    def test_explicit_skip_is_forward_only_manual_incomplete_and_recorded(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            self.run_sync(output, through_date=date(2026, 10, 15))
            for target in (date(2026, 9, 1), date(2026, 9, 11), date(2026, 10, 16)):
                before = (output / "backfill-state.json").read_bytes()
                with self.assertRaisesRegex(ValueError, "只能向前"):
                    self.run_sync(output, backfill_skip_to_date=target,
                                  fetch_incremental=lambda _: self.fail("must not request"))
                self.assertEqual((output / "backfill-state.json").read_bytes(), before)
            log = io.StringIO()
            with redirect_stdout(log):
                report = self.run_sync(output, backfill_skip_to_date=date(2026, 10, 1))
            state = json.loads((output / "backfill-state.json").read_text())
            self.assertEqual(state["next_date"], "2026-10-11")
            self.assertEqual(state["cursor_skips"][-1]["from_date"], "2026-09-11")
            self.assertEqual(state["cursor_skips"][-1]["to_date"], "2026-10-01")
            self.assertEqual(report["backfill"]["cursor_skip"], state["cursor_skips"][-1])
            self.assertIn('"backfill_cursor_skip"', log.getvalue())
            for options in ({"scheduled": True}, {"fetch_mode": "per_license"}):
                with self.assertRaisesRegex(ValueError, "只允許手動"):
                    self.run_sync(output, backfill_skip_to_date=date(2026, 10, 12), **options)
            self.run_sync(output)
            with self.assertRaisesRegex(ValueError, "只允許手動"):
                self.run_sync(output, backfill_skip_to_date=date(2026, 10, 16))

    def test_400_windows_are_allowed(self):
        with tempfile.TemporaryDirectory() as directory, redirect_stdout(io.StringIO()):
            report = self.run_sync(Path(directory), max_backfill_windows=400,
                                   backfill_start_date=date(2010, 1, 1), fetch_incremental=lambda _: EMPTY)
            self.assertEqual(report["backfill"]["windows"], 400)

    def test_response_limit_is_clear_and_does_not_skip_window(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            with patch("tools.inserts.tfda_structured.MAX_RESPONSE_BYTES", 20):
                with self.assertRaisesRegex(UpdateBatchError, "超過 64 MiB 上限"):
                    self.run_sync(output)
            state = json.loads((output / "backfill-state.json").read_text())
            self.assertEqual(state["next_date"], "2026-09-01")
            self.assertFalse(state["complete"])
            self.assertFalse((output / "documents").exists())

    def test_200_windows_are_bounded_spaced_and_logged_even_when_empty(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            log = io.StringIO()
            with patch("tools.pipeline.fetch_updates.RateLimiter") as limiter, redirect_stdout(log):
                report = self.run_sync(output, max_backfill_windows=200, request_delay=2,
                                       backfill_start_date=date(2020, 1, 1), fetch_incremental=lambda _: EMPTY)
            limiter.assert_called_once_with(2)
            self.assertEqual(limiter.return_value.wait.call_count, 200)
            result = report["backfill"]
            self.assertEqual(result["windows"], 200)
            self.assertEqual(result["response_bytes"], 200 * len(EMPTY))
            self.assertEqual(len(log.getvalue().splitlines()), 200)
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
            self.run_sync(output, max_backfill_windows=10)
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
            self.run_sync(output)
            with self.assertRaises(IncrementalAuthorizationError):
                self.run_sync(output, allow_incremental=False)
            (output / "updates-state.json").unlink()
            for mode in ("date_backfill", "per_license"):
                with self.assertRaisesRegex(ValueError, "增量游標遺失"):
                    self.run_sync(output, fetch_mode=mode)


if __name__ == "__main__":
    unittest.main()
