from contextlib import redirect_stderr, redirect_stdout
from datetime import date
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tests.test_state_manifest import official_fixture
from tools.pipeline.fetch_updates import UpdateBatchError, fetch_updates
from tools.pipeline.static_release import StaticReleaseError, atomic_json
from tools.pipeline.state_manifest import build_manifest
from tools.pipeline.sync_structured import main, sync_structured


ROOT = Path(__file__).resolve().parents[1]
XML = (ROOT / "tests/fixtures/structured-51123456.xml").read_bytes()
EMPTY = b"<ROOTDOCUMENT></ROOTDOCUMENT>"


class PartialProgressTests(unittest.TestCase):
    def run_failed_cli(self, root, official_dir, fetch, *extra):
        report = root / "sync-report.json"
        marker = root / "github-output"
        marker.write_text("")
        args = ["sync_structured.py", "--license-source", str(official_dir / "raw/licenses.raw"),
                "--output-dir", str(root / "structured"), "--report", str(report),
                "--fetch-mode", "date_backfill", "--backfill-start-date", "2026-09-01",
                "--through-date", "2026-10-01", "--max-backfill-windows", "30",
                "--max-update-windows", "3", "--request-delay", "0",
                "--incremental-authorization", "authorized", *extra]
        def run(*args, **kwargs):
            return sync_structured(*args, **kwargs, fetch_incremental=fetch)
        log, errors = io.StringIO(), io.StringIO()
        with patch("sys.argv", args), patch.dict(os.environ, {"GITHUB_OUTPUT": str(marker)}), \
             patch("tools.pipeline.sync_structured.sync_structured", side_effect=run), \
             patch("tools.pipeline.fetch_updates.time.sleep"), redirect_stdout(log), redirect_stderr(errors):
            with self.assertRaises(SystemExit) as caught:
                main()
        self.assertEqual(caught.exception.code, 1)
        self.assertIn("read timed out", errors.getvalue())
        return json.loads(report.read_text()), marker.read_text(), report

    def test_failed_backfill_cli_marks_progress_and_full_validation_still_applies(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            official_dir = official_fixture(root)
            def fetch(query):
                if query.start_date >= "2026-09-03":
                    raise TimeoutError("read timed out")
                return XML
            report, marker, report_path = self.run_failed_cli(root, official_dir, fetch)
            self.assertEqual(marker, "partial_progress=true\n")
            self.assertEqual(report["progress"]["windows"], 2)
            self.assertEqual(report["progress"]["next_date"], "2026-09-08")
            self.assertEqual(len(report["progress"]["unretrievable_days"]), 5)
            structured = root / "structured"
            with self.assertRaisesRegex(StaticReleaseError, "未解決錯誤"):
                build_manifest(official_dir, structured, allow_small_fixtures=True)
            manifest = build_manifest(official_dir, structured, allow_small_fixtures=True,
                                      checkpoint_report=report_path)
            self.assertTrue(manifest["partial_progress"])
            self.assertEqual(manifest["backfill_next_date"], "2026-09-08")
            self.assertEqual(manifest["downloaded_licenses"], 1)
            # Even otherwise consistent evidence may only describe single days.
            forged = json.loads(json.dumps(report))
            forged["progress"]["window_results"][0]["start"] = "2026-08-31"
            atomic_json(report_path, forged)
            with self.assertRaisesRegex(StaticReleaseError, "進度證據"):
                build_manifest(official_dir, structured, allow_small_fixtures=True, checkpoint_report=report_path)
            atomic_json(report_path, report)
            # A marker is not a substitute for document or source validation.
            document = structured / "documents/51/51123456.json"
            saved = document.read_bytes()
            document.write_text('{}')
            with self.assertRaises(StaticReleaseError):
                build_manifest(official_dir, structured, allow_small_fixtures=True, checkpoint_report=report_path)
            document.write_bytes(saved)
            raw = official_dir / "raw/licenses.raw"
            raw.write_bytes(raw.read_bytes() + b"corrupt")
            with self.assertRaises(StaticReleaseError):
                build_manifest(official_dir, structured, allow_small_fixtures=True, checkpoint_report=report_path)

    def test_incremental_failure_saves_completed_days_and_rejects_forged_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            official_dir = official_fixture(root)
            structured = root / "structured"
            with redirect_stdout(io.StringIO()):
                sync_structured(official_dir / "raw/licenses.raw", structured, fetch_mode="date_backfill",
                                backfill_start_date=date(2026, 9, 1), through_date=date(2026, 9, 10), max_backfill_windows=30,
                                allow_incremental=True, request_delay=0, fetch_incremental=lambda _: XML)
            def fetch(query):
                # Two single days complete before the third persistently fails.
                if query.start_date == query.end_date and query.start_date in ("2026-09-11", "2026-09-12"):
                    return EMPTY
                raise TimeoutError("read timed out")
            report, marker, report_path = self.run_failed_cli(root, official_dir, fetch)
            self.assertTrue(report["partial_progress"])
            self.assertEqual(marker, "partial_progress=true\n")
            self.assertEqual(report["progress"]["windows"], 2)
            self.assertFalse(report["progress"]["backfill"])
            state = json.loads((structured / "updates-state.json").read_text())
            self.assertEqual(state["next_date"], "2026-09-13")
            manifest = build_manifest(official_dir, structured, allow_small_fixtures=True,
                                      checkpoint_report=report_path)
            self.assertEqual(manifest["incremental_next_date"], "2026-09-13")
            with self.assertRaisesRegex(StaticReleaseError, "未解決錯誤"):
                build_manifest(official_dir, structured, allow_small_fixtures=True)
            with self.assertRaisesRegex(StaticReleaseError, "不可作為發布"):
                build_manifest(official_dir, structured, allow_small_fixtures=True,
                               checkpoint_report=report_path, require_incremental=True)
            report["progress"]["next_date"] = "2026-09-14"
            atomic_json(report_path, report)
            with self.assertRaisesRegex(StaticReleaseError, "進度證據"):
                build_manifest(official_dir, structured, allow_small_fixtures=True, checkpoint_report=report_path)

    def test_first_window_failure_has_no_commit_marker_but_explicit_skip_is_saved(self):
        def fail(query):
            raise ValueError("read timed out")
        for skip in (False, True):
            with self.subTest(skip=skip), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                official_dir = official_fixture(root)
                extra = ("--backfill-skip-to-date", "2026-09-11") if skip else ()
                report, marker, report_path = self.run_failed_cli(root, official_dir, fail, *extra)
                self.assertEqual(report["partial_progress"], skip)
                self.assertEqual(marker, "partial_progress=true\n" if skip else "")
                if skip:
                    self.assertEqual(report["progress"]["windows"], 0)
                    manifest = build_manifest(official_dir, root / "structured", allow_small_fixtures=True,
                                              checkpoint_report=report_path)
                    self.assertEqual(manifest["backfill_next_date"], "2026-09-11")

    def test_five_failed_days_without_success_save_checkpoint_even_on_final_day(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            official_dir = official_fixture(root)
            def fail(query):
                raise TimeoutError("read timed out")
            report, marker, path = self.run_failed_cli(root, official_dir, fail,
                                                      "--backfill-start-date", "2026-09-27")
            self.assertEqual(marker, "partial_progress=true\n")
            self.assertEqual(report["progress"]["windows"], 0)
            self.assertEqual(report["progress"]["next_date"], "2026-10-02")
            self.assertEqual(len(report["progress"]["unretrievable_days"]), 5)
            structured = root / "structured"
            state = build_manifest(official_dir, structured, allow_small_fixtures=True, checkpoint_report=path)
            self.assertEqual(state["unretrievable_day_count"], 5)
            self.assertFalse(state["backfill_complete"])
            with redirect_stdout(io.StringIO()):
                sync_structured(official_dir / "raw/licenses.raw", structured,
                                fetch_mode="date_backfill", through_date=date(2026, 10, 1),
                                allow_incremental=True, request_delay=0,
                                fetch_incremental=lambda _: self.fail("Cursor is past the last day"))
            state = build_manifest(official_dir, structured, allow_small_fixtures=True, allow_initial_building=True)
            self.assertTrue(state["backfill_complete"])
            self.assertEqual(state["pending_per_license_licenses"], 2)

    def test_write_failure_after_success_cannot_authorize_partial_commit(self):
        with tempfile.TemporaryDirectory() as directory, redirect_stdout(io.StringIO()):
            output = Path(directory)
            documents_written = 0
            def write(path, value):
                nonlocal documents_written
                if "documents" in path.parts:
                    documents_written += 1
                    if documents_written == 2:
                        raise OSError("disk full")
                atomic_json(path, value)
            with patch("tools.pipeline.fetch_updates.atomic_json", side_effect=write):
                with self.assertRaisesRegex(UpdateBatchError, "disk full") as caught:
                    fetch_updates(ROOT / "tests/fixtures/pipeline_sources/licenses.raw", output,
                                  start_date=date(2026, 9, 1), through_date=date(2026, 9, 20),
                                  max_windows=30, backfill=True, request_delay=0, fetch=lambda _: XML)
            self.assertIsNone(caught.exception.progress)

    def test_malformed_document_fails_entire_window_and_logs_precise_position(self):
        malformed = XML.replace(b"</ROOTDOCUMENT>", b"<DOCUMENT><INFO></DOCUMENT></ROOTDOCUMENT>")
        offset = malformed.rindex(b"</DOCUMENT>") + 2
        log = io.StringIO()
        with tempfile.TemporaryDirectory() as directory, redirect_stdout(log):
            output = Path(directory)
            def fetch(query):
                return EMPTY if query.start_date == "2026-09-01" else malformed
            with self.assertRaisesRegex(UpdateBatchError, "不是有效 XML") as caught:
                fetch_updates(ROOT / "tests/fixtures/pipeline_sources/licenses.raw", output,
                              start_date=date(2026, 9, 1), through_date=date(2026, 9, 20),
                              max_windows=30, backfill=True, request_delay=0, fetch=fetch)
            self.assertEqual(caught.exception.progress["windows"], 1)
            state = json.loads((output / "backfill-state.json").read_text())
            self.assertEqual(state["next_date"], "2026-09-02")
            self.assertFalse(list((output / "documents").rglob("*.json")))
        events = [json.loads(line)["date_window"] for line in log.getvalue().splitlines()]
        self.assertEqual(len(events), 2)  # Syntax errors do not retry or split.
        self.assertEqual(events[-1]["start"], "2026-09-02")
        self.assertEqual(events[-1]["response_bytes"], len(malformed))
        self.assertIn(f"byte offset={offset};", events[-1]["message"])
        self.assertIn("context[", events[-1]["message"])
        self.assertLessEqual(len(events[-1]["message"]), 500)


if __name__ == "__main__":
    unittest.main()
