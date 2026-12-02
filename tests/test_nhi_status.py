"""Independent NHI failure state and label release, without network."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock

from tools.nhi.status import read_state, record_result
from tools.nhi.update_from_official import update_rules
from tools.pipeline.static_release import build_release
from tests.test_static_release import arguments

FIXTURE = Path(__file__).parent / "fixtures/nhi/rules.json"
CHECKED = "2026-12-02T12:00:00+08:00"


def failed_status(path, error="fixture NHI download failed"):
    payload = {"schema_version": 1, "nhi_rules_status": "failed",
               "nhi_rules_last_error": error, "nhi_rules_last_checked_at": CHECKED}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload))
    return payload


class NhiStatusTests(unittest.TestCase):
    def test_download_failure_preserves_old_bytes_or_absence_and_records_failure(self):
        for has_previous in (True, False):
            with self.subTest(has_previous=has_previous), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                rules_path = root / "rules.json"
                if has_previous:
                    rules_path.write_bytes(FIXTURE.read_bytes())
                with self.assertRaisesRegex(RuntimeError, "fixture failure"):
                    update_rules(rules_path, json.loads((Path(__file__).resolve().parents[1] / "tools/nhi/rules_source.json").read_text()),
                                 expected_chapters={"1.1"}, fetch=Mock(side_effect=RuntimeError("fixture failure")))
                result_path = root / "result.json"
                result_path.write_text(json.dumps({"status": "failed", "message": "fixture failure"}))
                status_path = root / "status.json"
                record_result(result_path, 1, status_path)
                rules, status = read_state(rules_path, status_path)
                self.assertEqual(status["nhi_rules_status"], "failed")
                self.assertEqual(status["nhi_rules_last_error"], "fixture failure")
                self.assertTrue(status["nhi_rules_last_checked_at"])
                if has_previous:
                    self.assertEqual(rules_path.read_bytes(), FIXTURE.read_bytes())
                    self.assertEqual(rules["meta"]["version_date"], "2026-07-23")
                else:
                    self.assertIsNone(rules)
                    self.assertFalse(rules_path.exists())

    def test_crash_or_inconsistent_result_never_becomes_ready_and_recovery_clears_error(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            result = root / "result.json"
            output = root / "status.json"
            status = record_result(result, 9, output)
            self.assertEqual(status["nhi_rules_status"], "failed")
            self.assertIn("exit 9", status["nhi_rules_last_error"])
            result.write_text('{"status":"ready","message":"OK"}')
            self.assertEqual(record_result(result, 1, output)["nhi_rules_status"], "failed")
            status = record_result(result, 0, output)
            self.assertEqual(status["nhi_rules_status"], "ready")
            self.assertEqual(status["nhi_rules_last_error"], "")
            with self.assertRaisesRegex(ValueError, "缺檔"):
                read_state(root / "missing.json", output)

    def test_failure_and_previous_version_or_unavailable_propagate_into_real_release(self):
        for has_previous in (True, False):
            with self.subTest(has_previous=has_previous), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                rules_path = root / "nhi/rules.json"
                status_path = root / "nhi/status.json"
                expected = failed_status(status_path)
                if has_previous:
                    rules_path.write_bytes(FIXTURE.read_bytes())
                args = arguments(root / "releases", "nhi-failure")
                args.nhi_rules, args.nhi_status = rules_path, status_path
                result = build_release(args)
                site = root / "releases/releases/nhi-failure/site"
                release = json.loads((site / "data/release.json").read_text())
                index = json.loads((site / "data/nhi/index.json").read_text())
                state_version = "2026-07-23" if has_previous else ""
                for payload in (result, release, index):
                    for field in ("nhi_rules_status", "nhi_rules_last_error", "nhi_rules_last_checked_at"):
                        self.assertEqual(payload[field], expected[field])
                self.assertEqual(release["nhi_rules_version_date"], state_version)
                self.assertEqual(index["available"], has_previous)
                self.assertEqual((site / "data/nhi/rules.json").exists(), has_previous)
                self.assertTrue(list((site / "data/documents").glob("*.json")), "Labels must still be published")
                self.assertEqual(rules_path.exists(), has_previous)
                if has_previous:
                    self.assertEqual(rules_path.read_bytes(), FIXTURE.read_bytes())

    def test_retained_rules_missing_new_chapter_do_not_block_label_release(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            status_path = root / "nhi/status.json"
            failed_status(status_path)
            rules_path = root / "nhi/rules.json"
            rules = json.loads(FIXTURE.read_text())
            del rules["chapters"]["1.1"]
            rules_path.write_text(json.dumps(rules))
            args = arguments(root / "releases", "old-rules")
            args.nhi_rules, args.nhi_status = rules_path, status_path
            build_release(args)
            site = root / "releases/releases/old-rules/site"
            index = json.loads((site / "data/nhi/index.json").read_text())
            self.assertEqual(index["missing_chapters"], ["1.1"])
            self.assertTrue(list((site / "data/documents").glob("*.json")))
            self.assertFalse((site / "data/nhi/rules.json").exists(), "Never publish an empty rule file")

    def test_state_manifest_hash_includes_failure_status_even_without_rules(self):
        from tests.test_state_manifest import official_fixture
        from tools.pipeline.state_manifest import build_manifest
        from tools.pipeline.sync_structured import sync_structured
        from datetime import date
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            current = official_fixture(root)
            structured = root / "structured"
            sync_structured(current / "raw/licenses.raw", structured, max_initial_items=1,
                            request_delay=0, through_date=date(2099, 1, 1),
                            fetch_initial=lambda _: b"<ROOTDOCUMENT></ROOTDOCUMENT>")
            path = root / "nhi/status.json"
            failed_status(path)
            args = dict(allow_small_fixtures=True, nhi_rules=root / "nhi/rules.json", nhi_status=path)
            first = build_manifest(current, structured, **args)
            self.assertEqual(first["nhi_rules_status"], "failed")
            self.assertIsNone(first["nhi_rules"])
            failed_status(path, "a later failure")
            second = build_manifest(current, structured, **args)
            self.assertNotEqual(first["data_sha256"], second["data_sha256"])
