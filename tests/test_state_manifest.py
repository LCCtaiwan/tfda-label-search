import json
from datetime import date
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

from tools.pipeline.official_snapshot import build_snapshot
from tools.pipeline.static_release import SOURCE_ORDER, StaticReleaseError, active_catalog
from tools.pipeline.state_manifest import (
    build_manifest,
    summarize_incremental,
    summarize_state,
    validate_downloaded_documents,
    validate_git_payload,
)
from tools.sources import official


ROOT = Path(__file__).resolve().parents[1]


def official_fixture(root: Path) -> Path:
    specs = official.load_sources()
    fixtures = ROOT / "tests" / "fixtures" / "pipeline_sources"
    payloads = {
        specs[name]["url"]: (fixtures / f"{name}.raw").read_bytes()
        for name in SOURCE_ORDER
    }
    snapshot_root = root / "snapshot-root"
    build_snapshot(
        snapshot_root,
        "fixture",
        download=lambda url: payloads[url],
        allow_small_fixtures=True,
    )
    snapshot = snapshot_root / "snapshots" / "fixture"
    destination = root / "official"
    shutil.copytree(snapshot / "raw", destination / "raw")
    shutil.copy2(snapshot / "manifest.json", destination / "manifest.json")
    return destination


class StateManifestTests(unittest.TestCase):
    def test_downloaded_empty_text_does_not_inflate_public_coverage(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            official_dir = official_fixture(root)
            structured = root / "structured"
            payload = json.loads((ROOT / "tests/fixtures/structured-real-sample.json").read_text())
            number = payload["documents"][0]["license_no"]
            for document in payload["documents"]:
                for section in document["sections"]:
                    section["content_text"] = " "
            destination = structured / "documents/01/01016162.json"
            destination.parent.mkdir(parents=True)
            destination.write_text(json.dumps(payload))
            bundle = official.build_bundle("licenses", (official_dir / "raw/licenses.raw").read_bytes(), allow_small=True)
            (structured / "state.json").write_text(json.dumps({
                "schema_version": 1, "catalog_hash": bundle["content_hash"],
                "items": {number: {"status": "downloaded", "license_code": "01016162"}},
            }))
            manifest = build_manifest(
                official_dir, structured, allow_small_fixtures=True,
                require_incremental=True, allow_initial_building=True,
                max_incremental_lag_days=14,
            )
            self.assertEqual(manifest["downloaded_licenses"], 1)
            self.assertEqual(manifest["structured_text_licenses"], 0)
            self.assertEqual(manifest["structured_coverage"], 0)

    def test_summary_uses_active_licenses_as_denominator(self):
        active = {"A": {}, "B": {}, "C": {}}
        state = {
            "schema_version": 1,
            "items": {
                "A": {"status": "downloaded"},
                "B": {"status": "no_document"},
            },
        }
        summary = summarize_state(state, active, [Path("01/a.json")])
        self.assertEqual(summary["active_licenses"], 3)
        self.assertEqual(summary["checked_licenses"], 2)
        self.assertEqual(summary["downloaded_licenses"], 1)
        self.assertEqual(summary["pending_licenses"], 1)
        self.assertFalse(summary["complete"])

    def test_retired_license_is_reported_but_not_in_current_denominator(self):
        summary = summarize_state(
            {"schema_version": 1, "items": {"OLD": {"status": "downloaded"}}},
            {"A": {}},
            [],
        )
        self.assertEqual(summary["active_licenses"], 1)
        self.assertEqual(summary["retired_state_items"], 1)
        self.assertEqual(summary["pending_licenses"], 1)

    def test_missing_downloaded_file_stops_state_commit(self):
        with self.assertRaises(StaticReleaseError):
            summarize_state(
                {"schema_version": 1, "items": {"A": {"status": "downloaded"}}},
                {"A": {}},
                [],
            )

    def test_downloaded_state_requires_its_exact_matching_document(self):
        number = "衛部藥製字第123456號"
        active = {number: {"license_code": "51123456"}}
        state = {
            "schema_version": 1,
            "items": {
                number: {"status": "downloaded", "license_code": "51123456"}
            },
        }
        with tempfile.TemporaryDirectory() as directory:
            structured = Path(directory)
            unrelated = structured / "documents" / "99" / "99999999.json"
            unrelated.parent.mkdir(parents=True)
            unrelated.write_text(json.dumps({
                "schema_version": 1,
                "document_count": 1,
                "documents": [{"license_no": "其他藥證"}],
            }, ensure_ascii=False), encoding="utf-8")
            with self.assertRaisesRegex(StaticReleaseError, "找不到對應仿單檔"):
                validate_downloaded_documents(structured, state, active)

            expected = structured / "documents" / "51" / "51123456.json"
            expected.parent.mkdir(parents=True)
            expected.write_text(json.dumps({
                "schema_version": 1,
                "document_count": 1,
                "documents": [{"license_no": "錯誤藥證"}],
            }, ensure_ascii=False), encoding="utf-8")
            with self.assertRaisesRegex(StaticReleaseError, "內容與續傳狀態不符"):
                validate_downloaded_documents(structured, state, active)

            expected.write_text(json.dumps({
                "schema_version": 1,
                "document_count": 1,
                "documents": [{"license_no": number}],
            }, ensure_ascii=False), encoding="utf-8")
            with self.assertRaisesRegex(StaticReleaseError, "沒有對應的 downloaded 狀態"):
                validate_downloaded_documents(structured, state, active)

    def test_build_manifest_validates_a_complete_fixture_state(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            official_dir = official_fixture(root)
            structured_dir = root / "structured"
            structured_dir.mkdir()
            license_bundle = official.build_bundle(
                "licenses",
                (official_dir / "raw" / "licenses.raw").read_bytes(),
                allow_small=True,
            )
            active = active_catalog(license_bundle)
            (structured_dir / "state.json").write_text(json.dumps({
                "schema_version": 1,
                "catalog_hash": license_bundle["content_hash"],
                "items": {number: {"status": "no_document"} for number in active},
            }, ensure_ascii=False), encoding="utf-8")

            manifest = build_manifest(
                official_dir, structured_dir, allow_small_fixtures=True
            )
            # Partial initial construction may publish; missing cursor after
            # completion, or a stale cursor even during partial construction, may not.
            state_path = structured_dir / "state.json"
            complete_state = state_path.read_text()
            partial = json.loads(complete_state)
            partial["items"].pop(next(iter(active)))
            state_path.write_text(json.dumps(partial))
            partial_manifest = build_manifest(
                official_dir, structured_dir, allow_small_fixtures=True,
                require_incremental=True, allow_initial_building=True,
                max_incremental_lag_days=14,
            )
            self.assertFalse(partial_manifest["complete"])
            self.assertFalse(partial_manifest["incremental_initialized"])
            partial["incremental_initialized"] = True
            state_path.write_text(json.dumps(partial))
            with self.assertRaisesRegex(StaticReleaseError, "游標遺失"):
                build_manifest(official_dir, structured_dir, allow_small_fixtures=True, allow_initial_building=True)
            partial.pop("incremental_initialized")
            partial["items"][next(iter(active))] = {"status": "failed"}
            state_path.write_text(json.dumps(partial))
            with self.assertRaisesRegex(StaticReleaseError, "失敗或未知"):
                build_manifest(official_dir, structured_dir, allow_small_fixtures=True, allow_initial_building=True)
            state_path.write_text(complete_state)
            self.assertEqual(manifest["official_snapshot_age_days"], 0)
            with self.assertRaisesRegex(StaticReleaseError, "增量更新游標"):
                build_manifest(
                    official_dir,
                    structured_dir,
                    allow_small_fixtures=True,
                    require_incremental=True,
                    allow_initial_building=True,
                )
            (structured_dir / "updates-state.json").write_text(json.dumps({
                "schema_version": 1,
                "catalog_hash": license_bundle["content_hash"],
                "next_date": "2020-01-01",
            }), encoding="utf-8")
            with self.assertRaisesRegex(StaticReleaseError, "超過 14 天門檻"):
                build_manifest(
                    official_dir,
                    structured_dir,
                    allow_small_fixtures=True,
                    require_incremental=True,
                    max_incremental_lag_days=14,
                )
            partial["items"].pop(next(iter(active)))
            state_path.write_text(json.dumps(partial))
            with self.assertRaisesRegex(StaticReleaseError, "超過 14 天門檻"):
                build_manifest(
                    official_dir, structured_dir, allow_small_fixtures=True,
                    require_incremental=True, allow_initial_building=True,
                    max_incremental_lag_days=14,
                )

            snapshot_manifest_path = official_dir / "manifest.json"
            snapshot_manifest = json.loads(
                snapshot_manifest_path.read_text(encoding="utf-8")
            )
            snapshot_manifest["created_at"] = "2020-01-01T00:00:00Z"
            snapshot_manifest_path.write_text(
                json.dumps(snapshot_manifest, ensure_ascii=False), encoding="utf-8"
            )
            with self.assertRaisesRegex(StaticReleaseError, "官方來源 snapshot 已"):
                build_manifest(
                    official_dir,
                    structured_dir,
                    allow_small_fixtures=True,
                    max_official_snapshot_age_days=14,
                )

        self.assertTrue(manifest["complete"])
        self.assertEqual(manifest["checked_licenses"], len(active))
        self.assertGreater(manifest["file_count"], 0)
        self.assertGreater(manifest["total_bytes"], 0)
        self.assertEqual(len(manifest["data_sha256"]), 64)

    def test_modified_raw_source_is_rejected_even_when_manifest_says_ready(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            official_dir = official_fixture(root)
            structured_dir = root / "structured"
            structured_dir.mkdir()
            license_payload = (official_dir / "raw" / "licenses.raw").read_bytes()
            license_bundle = official.build_bundle(
                "licenses", license_payload, allow_small=True
            )
            active = active_catalog(license_bundle)
            (structured_dir / "state.json").write_text(json.dumps({
                "schema_version": 1,
                "catalog_hash": license_bundle["content_hash"],
                "items": {number: {"status": "no_document"} for number in active},
            }, ensure_ascii=False), encoding="utf-8")
            ingredient_path = official_dir / "raw" / "ingredients.raw"
            ingredient_path.write_bytes(ingredient_path.read_bytes() + b"\n")

            with self.assertRaisesRegex(StaticReleaseError, "SHA-256"):
                build_manifest(
                    official_dir, structured_dir, allow_small_fixtures=True
                )

    def test_git_payload_limit_fails_before_commit(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            oversized = root / "too-large.raw"
            oversized.write_bytes(b"1234")
            with self.assertRaises(StaticReleaseError):
                validate_git_payload([oversized], root, max_bytes=3)

    def test_incremental_state_reports_lag_and_rejects_errors(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "updates-state.json"
            path.write_text(json.dumps({
                "schema_version": 1,
                "catalog_hash": "catalog",
                "next_date": "2020-01-01",
            }), encoding="utf-8")
            summary = summarize_incremental(path, "catalog")
            self.assertTrue(summary["incremental_initialized"])
            self.assertGreater(summary["incremental_lag_days"], 0)

            state = json.loads(path.read_text(encoding="utf-8"))
            state["last_error"] = {"message": "temporary"}
            path.write_text(json.dumps(state), encoding="utf-8")
            with self.assertRaises(StaticReleaseError):
                summarize_incremental(path, "catalog")

    def test_daily_cursor_lag_counts_unfinished_calendar_days(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "updates-state.json"
            for next_day, expected in (("2026-09-13", 3), ("2026-09-15", 1), ("2026-09-16", 0)):
                path.write_text(json.dumps({"schema_version": 1, "catalog_hash": "catalog",
                                            "next_date": next_day}))
                with patch("tools.pipeline.state_manifest.closed_through_date", return_value=date(2026, 9, 15)):
                    self.assertEqual(summarize_incremental(path, "catalog")["incremental_lag_days"], expected)


if __name__ == "__main__":
    unittest.main()
