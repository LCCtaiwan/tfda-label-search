import json
from argparse import Namespace
from datetime import date
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

from tools.pipeline.approval_summary import build_approval_summary
from tools.pipeline.official_snapshot import build_snapshot
from tools.pipeline.release_preflight import run_preflight
from tools.pipeline.sync_structured import sync_structured
from tools.pipeline.state_manifest import build_manifest
from tools.pipeline.static_release import SOURCE_ORDER, build_release, parse_args
from tests.test_state_manifest import official_fixture
from tools.sources import official


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures"


class OfflineDeploymentTests(unittest.TestCase):
    def test_partial_initial_build_with_zero_text_publishes_honest_metadata(self):
        specs = official.load_sources()
        source_dir = FIXTURES / "pipeline_sources"
        payloads = {specs[name]["url"]: (source_dir / f"{name}.raw").read_bytes() for name in SOURCE_ORDER}
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            build_snapshot(root / "snapshots", "partial", download=lambda url: payloads[url], allow_small_fixtures=True)
            current = root / "snapshots/snapshots/partial"
            structured = root / "structured"
            sync_structured(
                current / "raw/licenses.raw", structured, max_initial_items=1,
                request_delay=0, through_date=date(2099, 1, 1),
                fetch_initial=lambda _: b"<ROOTDOCUMENT></ROOTDOCUMENT>",
                fetch_incremental=lambda _: self.fail("Initial build must not call incremental API"),
            )
            state_manifest = build_manifest(
                current, structured, allow_small_fixtures=True,
                require_incremental=True, allow_initial_building=True,
                max_incremental_lag_days=14, max_official_snapshot_age_days=14,
            )
            self.assertFalse(state_manifest["complete"])
            self.assertEqual(state_manifest["pending_licenses"], 1)
            # Exercise real CLI defaults and the valid, entirely empty label directory.
            with patch("sys.argv", [
                "static_release.py", "--release-id", "partial",
                "--release-root", str(root / "candidate"),
                "--source-dir", str(current / "raw"),
                "--source-manifest", str(current / "manifest.json"),
                "--structured-dir", str(structured / "documents"),
                "--app-revision", "a" * 40, "--data-revision", "b" * 40,
                "--max-official-snapshot-age-days", "14", "--allow-small-fixtures",
            ]):
                args = parse_args()
            self.assertEqual(args.min_structured_coverage, 0)
            release = build_release(args)
            release_dir = root / "candidate/releases/partial"
            site = release_dir / "site"
            preflight = run_preflight(ROOT / "config/publication-policy.json", site, ROOT)
            (root / "verified.json").write_text(json.dumps(state_manifest))
            (root / "preflight.json").write_text(json.dumps(preflight))
            summary = build_approval_summary(
                release_dir / "manifest.json", release_dir / "coverage.json",
                root / "verified.json", root / "preflight.json", site / "data/synonyms.json",
            )
            self.assertIn("初次建庫未完成", summary)
            self.assertEqual(release["coverage"]["structured_coverage"], 0)
            self.assertEqual(release["coverage"]["metadata_only_licenses"], 2)
            public = json.loads((site / "data/coverage.json").read_text())
            self.assertEqual(public["searchable_text_documents"], 0)
            self.assertEqual(public["document_count"], 2)
            published = (release_dir / "documents.json").read_text()
            self.assertNotIn('"pdf_urls"', published)
            self.assertNotIn('exportpdf', published)
            for document in json.loads(published)["documents"]:
                self.assertTrue(document["official_url"].startswith("https://mcp.fda.gov.tw/im_detail_1/"))

    def test_date_backfill_to_validated_release_and_approval_summary(self):
        from tools.pipeline.fetch_updates import closed_through_date
        from datetime import timedelta
        specs = official.load_sources()
        payloads = {specs[name]["url"]: (FIXTURES / "pipeline_sources" / f"{name}.raw").read_bytes()
                    for name in SOURCE_ORDER}
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            build_snapshot(root / "snapshots", "backfill", download=lambda url: payloads[url], allow_small_fixtures=True)
            current = root / "snapshots/snapshots/backfill"
            structured = root / "structured"
            report = sync_structured(
                current / "raw/licenses.raw", structured, fetch_mode="date_backfill",
                backfill_start_date=closed_through_date() - timedelta(days=20),
                max_backfill_windows=30, through_date=closed_through_date(),
                allow_incremental=True, request_delay=0,
                fetch_initial=lambda _: self.fail("No per-license calls in date backfill"),
                fetch_incremental=lambda _: (FIXTURES / "structured-51123456.xml").read_bytes(),
            )
            self.assertTrue(report["backfill"]["complete"])
            state = build_manifest(current, structured, allow_small_fixtures=True,
                                   require_incremental=True, max_incremental_lag_days=0)
            self.assertTrue(state["backfill_complete"])
            self.assertEqual(state["downloaded_licenses"], 1)
            self.assertEqual(state["statuses"]["no_document"], 1)
            build_release(Namespace(
                release_id="backfill", release_root=root / "candidate", source_dir=current / "raw",
                source_manifest=current / "manifest.json",
                structured=list((structured / "documents").rglob("*.json")),
                min_structured_coverage=0, app_revision="a" * 40, data_revision="b" * 40,
                allow_small_fixtures=True, activate=False,
            ))
            release = root / "candidate/releases/backfill"
            preflight = run_preflight(ROOT / "config/publication-policy.json", release / "site", ROOT)
            (root / "state.json").write_text(json.dumps(state))
            (root / "preflight.json").write_text(json.dumps(preflight))
            summary = build_approval_summary(release / "manifest.json", release / "coverage.json",
                root / "state.json", root / "preflight.json", release / "site/data/synonyms.json")
            self.assertIn("網站容量", summary)
            self.assertEqual(len(list((release / "site/data/documents").glob("*.json"))), 1)

    @patch("tools.pipeline.fetch_updates.time.sleep")
    def test_failed_day_coverage_publishes_pending_counts_and_visible_banner(self, sleep):
        from datetime import timedelta
        from tools.pipeline.fetch_updates import closed_through_date
        from tools.pipeline.approval_summary import ApprovalSummaryError
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            current = official_fixture(root)
            structured = root / "structured"
            start = closed_through_date() - timedelta(days=1)
            sync_structured(
                current / "raw/licenses.raw", structured, fetch_mode="date_backfill",
                backfill_start_date=start, through_date=closed_through_date(), max_backfill_windows=30,
                allow_incremental=True, request_delay=0,
                fetch_incremental=lambda q: b"<html>server error</html>" if q.start_date == start.isoformat()
                else (FIXTURES / "structured-51123456.xml").read_bytes(),
            )
            state = build_manifest(current, structured, allow_small_fixtures=True,
                                   allow_initial_building=True, require_incremental=True, max_incremental_lag_days=0)
            self.assertFalse(state["complete"])
            self.assertEqual(state["unretrievable_day_count"], 1)
            self.assertEqual(state["pending_per_license_licenses"], 1)
            result = build_release(Namespace(
                release_id="gaps", release_root=root / "candidate", source_dir=current / "raw",
                source_manifest=current / "manifest.json", structured_dir=structured / "documents",
                structured=list((structured / "documents").rglob("*.json")), min_structured_coverage=0,
                app_revision="a" * 40, data_revision="b" * 40, allow_small_fixtures=True, activate=False,
            ))
            release = root / "candidate/releases/gaps"
            public = json.loads((release / "site/data/coverage.json").read_text())
            for key in ("unretrievable_day_count", "pending_per_license_licenses"):
                self.assertEqual(public[key], 1)
                self.assertEqual(result["coverage"][key], 1)
            html = (release / "site/index.html").read_text()
            self.assertIn('id="backfill-coverage"', html)
            self.assertIn("日期查詢失敗 1 天｜待逐張查詢 1 張藥證", html)
            preflight = run_preflight(ROOT / "config/publication-policy.json", release / "site", ROOT)
            (root / "state.json").write_text(json.dumps(state))
            (root / "preflight.json").write_text(json.dumps(preflight))
            args = (release / "manifest.json", release / "coverage.json", root / "state.json",
                    root / "preflight.json", release / "site/data/synonyms.json")
            summary = build_approval_summary(*args)
            self.assertIn("| 日期查詢失敗 | 1 天", summary)
            self.assertIn("| 待逐張查詢 | 1 張藥證", summary)
            state["unretrievable_day_count"] = 0
            (root / "state.json").write_text(json.dumps(state))
            with self.assertRaisesRegex(ApprovalSummaryError, "日期缺口"):
                build_approval_summary(*args)

    def test_data_state_to_validated_pages_candidate(self):
        specs = official.load_sources()
        source_dir = FIXTURES / "pipeline_sources"
        payloads = {
            specs[name]["url"]: (source_dir / f"{name}.raw").read_bytes()
            for name in SOURCE_ORDER
        }

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            snapshot_root = root / "snapshot-root"
            build_snapshot(
                snapshot_root,
                "offline-v1",
                activate=True,
                download=lambda url: payloads[url],
                allow_small_fixtures=True,
            )
            official_current = root / "state" / "official" / "current"
            snapshot = snapshot_root / "snapshots" / "offline-v1"
            shutil.copytree(snapshot / "raw", official_current / "raw")
            shutil.copy2(snapshot / "manifest.json", official_current / "manifest.json")

            structured = root / "state" / "structured"
            report = sync_structured(
                official_current / "raw" / "licenses.raw",
                structured,
                max_initial_items=100,
                request_delay=0,
                through_date=date(2099, 1, 1),
                fetch_initial=lambda query: (
                    FIXTURES / f"structured-{query.license_code}.xml"
                ).read_bytes(),
            )
            self.assertEqual(report["phase"], "initial_complete")
            initial_state = json.loads(
                (structured / "state.json").read_text(encoding="utf-8")
            )
            sync = sync_structured(
                official_current / "raw" / "licenses.raw",
                structured,
                max_initial_items=100,
                allow_incremental=True,
                request_delay=0,
                through_date=date.fromisoformat(initial_state["initial_started_on"]),
                fetch_initial=lambda _query: self.fail("完成後不應重抓逐藥證"),
                fetch_incremental=lambda _query: b"<ROOTDOCUMENT></ROOTDOCUMENT>",
            )
            self.assertEqual(sync["phase"], "incremental")
            state_manifest = build_manifest(
                official_current,
                structured,
                allow_small_fixtures=True,
                require_incremental=True,
                max_incremental_lag_days=0,
            )
            self.assertTrue(state_manifest["complete"])
            self.assertEqual(state_manifest["structured_coverage"], 1)
            self.assertEqual(state_manifest["incremental_lag_days"], 0)
            self.assertFalse((official_current / "normalized").exists())

            release_root = root / "candidate"
            release = build_release(Namespace(
                release_id="offline-v1",
                release_root=release_root,
                source_dir=official_current / "raw",
                source_manifest=official_current / "manifest.json",
                structured=sorted((structured / "documents").rglob("*.json")),
                min_structured_coverage=1.0,
                app_revision="a" * 40,
                data_revision="b" * 40,
                allow_small_fixtures=True,
                activate=False,
                nhi_rules=FIXTURES / "nhi/rules.json",
            ))
            release_dir = release_root / "releases" / "offline-v1"
            site = release_dir / "site"
            identity = json.loads((site / "data/release.json").read_text())
            self.assertEqual(identity["nhi_rules_version_date"], "2026-07-23")
            mapping = json.loads((site / "data/nhi/index.json").read_text())
            rules = json.loads((site / "data/nhi/rules.json").read_text())
            self.assertEqual(mapping["items"]["A016162100"][0]["chapters"], ["1.1"])
            self.assertIn("限符合官方條文", rules["chapters"]["1.1"]["text"])
            catalog = json.loads((site / "data" / "catalog.json").read_text(encoding="utf-8"))
            preflight = run_preflight(
                ROOT / "config" / "publication-policy.json", site, ROOT
            )
            state_report = root / "verified-data-state.json"
            preflight_report = root / "publication-preflight.json"
            state_report.write_text(json.dumps(state_manifest), encoding="utf-8")
            preflight_report.write_text(json.dumps(preflight), encoding="utf-8")
            approval_summary = build_approval_summary(
                release_dir / "manifest.json",
                release_dir / "coverage.json",
                state_report,
                preflight_report,
                site / "data" / "synonyms.json",
                min_structured_coverage=1.0,
                max_lag_days=0,
            )

        self.assertTrue(release["ready"])
        self.assertTrue(preflight["ready"])
        self.assertEqual(release["coverage"]["structured_coverage"], 1)
        self.assertEqual(catalog["document_count"], 2)
        self.assertIn("2（100.00%", approval_summary)
        self.assertIn("目前沒有正式核准的人工同義詞", approval_summary)
        self.assertFalse((release_root / "active.json").exists())


if __name__ == "__main__":
    unittest.main()
