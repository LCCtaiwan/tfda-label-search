"""Offline port of chapter/version/download invariants, using synthetic fixtures."""
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import Mock, patch

from tools.nhi import build_nhi_lookup as builder
from tools.nhi import update_from_official as updater

FIXTURES = Path(__file__).parent / "fixtures/nhi"


class NhiRulesTests(unittest.TestCase):
    def test_exact_chapter_boundary_children_and_verbatim_text(self):
        text = (FIXTURES / "chapters.txt").read_text()
        chapters, missing = builder.extract_chapters(text, {"1.1", "1.10", "9.26", "8.1"})
        self.assertEqual(missing, ["8.1"])
        self.assertEqual(chapters["1.1"]["text"], text[:text.index("1.10")].rstrip("\n"))
        self.assertIn("1.1.1 子章節", chapters["1.1"]["text"])
        self.assertNotIn("9.27", chapters["9.26"]["text"])
        self.assertNotIn("1.10", chapters["1.1"]["text"])

    def test_never_guess_parent_or_select_ambiguous_contents_heading(self):
        chapters, missing = builder.extract_chapters("9.26.Title\nRule\n9.26.Title\nOther", {"9.26", "9.26.1"})
        self.assertEqual(chapters, {})
        self.assertEqual(set(missing), {"9.26", "9.26.1"})
        self.assertEqual(builder.chapter_tokens("9.26.、 1.1；9.26"), ["9.26", "1.1"])
        with self.assertRaises(ValueError):
            builder.chapter_tokens("9.26 未知")

    def test_calendar_dates_regression_and_pdf_newer_are_rejected(self):
        for invalid in ["115.2.30", "115.13.1", "2026-07-23", "", "115.0.1"]:
            with self.subTest(invalid=invalid), self.assertRaises((ValueError, RuntimeError)):
                updater.version_key(invalid)
        self.assertEqual(updater.assess_source_versions("115.7.23", "115.7.22", "115.7.20"), "ready")
        with self.assertRaisesRegex(RuntimeError, "倒退"):
            updater.assess_source_versions("115.7.23", "115.7.23", "115.7.24")
        with self.assertRaisesRegex(RuntimeError, "新於"):
            updater.assess_source_versions("115.7.23", "115.7.24", "115.7.20")

    def test_source_discovery_and_redirect_allowlist(self):
        page = '<a href="/whole.docx">整份給付規定內容 Word</a><a href="/whole.pdf">整份 PDF</a>'
        self.assertEqual(updater.find_whole_rules_file(page, builder.OFFICIAL_RULES_PAGE, ".docx"), "https://www.nhi.gov.tw/whole.docx")
        with self.assertRaisesRegex(RuntimeError, "唯一"):
            updater.find_whole_rules_file(page.replace("整份", "部分"), builder.OFFICIAL_RULES_PAGE, ".pdf")
        for url in ["http://www.nhi.gov.tw/a", "https://evil.example/a", "https://user@www.nhi.gov.tw/a", "https://www.nhi.gov.tw:444/a"]:
            with self.subTest(url=url), self.assertRaises(RuntimeError):
                updater.checked_url(url)
        with self.assertRaises(RuntimeError):
            updater.OfficialRedirect().redirect_request(Mock(), None, 302, "", {}, "https://evil.example/a")

    def test_docx_text_and_modified_date_from_local_zip(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "rules.docx"
            with zipfile.ZipFile(path, "w") as archive:
                archive.writestr("docProps/core.xml", '<core><dcterms:modified>2026-07-23T12:00:00Z</dcterms:modified></core>')
                archive.writestr("word/document.xml", '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:p><w:r><w:t>1.1 Title</w:t><w:br/><w:t>原文「保留」。</w:t></w:r></w:p></w:document>')
            self.assertEqual(updater.detect_docx_modified_version(path), "115.7.23")
            self.assertEqual(builder.extract_docx_text(path, minimum_chars=1), "1.1 Title\n原文「保留」。")
            with self.assertRaisesRegex(RuntimeError, "文字過少"):
                builder.extract_docx_text(path)

    def test_truncated_download_and_validator_failure_preserve_target(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "rules.docx"
            path.write_bytes(b"prior validated bytes")
            response = Mock()
            response.__enter__ = Mock(return_value=response)
            response.__exit__ = Mock(return_value=False)
            response.geturl.return_value = "https://www.nhi.gov.tw/rules.docx"
            response.headers = {"Content-Length": "10"}
            response.read.side_effect = [b"short", b""]
            with patch.object(updater.urllib.request, "build_opener") as opener:
                opener.return_value.open.return_value = response
                with self.assertRaises(updater.TransientDownloadError):
                    updater.download(response.geturl(), path, attempts=1)
            self.assertEqual(path.read_bytes(), b"prior validated bytes")
            self.assertEqual(list(path.parent.glob("*.part")), [])

    def test_update_failures_leave_prior_json_unchanged(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "rules.json"
            prior = (FIXTURES / "rules.json").read_bytes()
            path.write_bytes(prior)
            with self.assertRaisesRegex(RuntimeError, "fixture download failure"):
                updater.update_rules(path, {"rulesPage": builder.OFFICIAL_RULES_PAGE},
                                     fetch=Mock(side_effect=RuntimeError("fixture download failure")))
            self.assertEqual(path.read_bytes(), prior)
            with self.assertRaisesRegex(RuntimeError, "同版內容"):
                self.run_mock_update(path)
            self.assertEqual(path.read_bytes(), prior)

    def run_mock_update(self, path, *, version="115.7.23", text=None, expected=None):
        # Mock only transport/document inspectors; splitting/validation/atomic write are real.
        def fetch(url, target, **kwargs):
            target.write_text('<a href="/whole.docx">整份 Word</a><a href="/whole.pdf">整份 PDF</a>')
            return url, ""
        if text is None:
            text = "\n".join(f"1.{i} Title\n原文條文。" for i in range(1, 101))
        with patch.object(updater, "inspect_rules_docx", return_value={"modifiedVersion": version, "sha256": "c" * 64}), \
             patch.object(updater, "inspect_rules_pdf", return_value={"metadataVersion": version, "sha256": "d" * 64}), \
             patch.object(updater, "detect_rules_version", return_value=version), \
             patch.object(builder, "extract_docx_text", return_value=text):
            return updater.update_rules(path, {"rulesPage": builder.OFFICIAL_RULES_PAGE}, fetch=fetch, expected_chapters=expected)

    def test_update_success_and_missing_chapters_never_replace_prior(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "rules.json"
            self.run_mock_update(path)
            saved = path.read_bytes()
            self.assertEqual(builder.read_rules(path)["meta"]["version_date"], "2026-07-23")
            for kwargs in [dict(version="115.7.22"), dict(version="115.7.24", text="1.1 Title\nToo short"),
                           dict(version="115.7.24", expected={"8.999"})]:
                with self.subTest(kwargs=kwargs), self.assertRaises(RuntimeError):
                    self.run_mock_update(path, **kwargs)
                self.assertEqual(path.read_bytes(), saved)

    def test_empty_or_inconsistent_json_is_rejected(self):
        payload = json.loads((FIXTURES / "rules.json").read_text())
        payload["meta"]["version_date"] = "2026-07-24"
        with self.assertRaisesRegex(ValueError, "不一致"):
            builder.validate_rules(payload)
        with self.assertRaises(ValueError):
            builder.validate_rules({"schema_version": 1, "chapters": {}})

    def test_failed_validator_keeps_complete_download_target(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "rules.docx"
            path.write_bytes(b"previous")
            response = Mock()
            response.__enter__ = Mock(return_value=response)
            response.__exit__ = Mock(return_value=False)
            response.geturl.return_value = "https://www.nhi.gov.tw/a.docx"
            response.headers = {"Content-Length": "4"}
            response.read.side_effect = [b"data", b""]
            with patch.object(updater.urllib.request, "build_opener") as opener:
                opener.return_value.open.return_value = response
                with self.assertRaisesRegex(RuntimeError, "bad document"):
                    updater.download(response.geturl(), path, attempts=1,
                                     validator=Mock(side_effect=RuntimeError("bad document")))
            self.assertEqual(path.read_bytes(), b"previous")
            self.assertEqual(list(path.parent.glob("*.part")), [])

    def test_nhi_workflow_gates_and_version_are_wired_to_existing_pipeline(self):
        root = Path(__file__).resolve().parents[1]
        refresh = (root / ".github/workflows/refresh-data.yml").read_text()
        deploy = (root / ".github/workflows/deploy-pages.yml").read_text()
        self.assertLess(refresh.index('update_from_official.py'), refresh.index('sync_structured.py'))
        self.assertIn('--items official/current/raw/nhi_items.raw', refresh)
        self.assertIn('git add README.md official structured nhi data-state-manifest.json', refresh)
        self.assertEqual(deploy.count('--nhi-rules state/nhi/rules.json'), 2)
        self.assertNotIn('continue-on-error', refresh)
        self.assertFalse((root / 'tools/nhi/template.html').exists())
        self.assertFalse((root / 'tests/nhi_port').exists())

    def test_state_manifest_includes_rules_in_hash_and_checks_old_json(self):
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
            path = root / "nhi/rules.json"
            path.parent.mkdir()
            path.write_bytes((FIXTURES / "rules.json").read_bytes())
            manifest = build_manifest(current, structured, allow_small_fixtures=True, nhi_rules=path)
            self.assertEqual(manifest["nhi_rules_version_date"], "2026-07-23")
            changed = json.loads(path.read_text())
            changed["chapters"]["1.1"]["text"] += "增補。"
            path.write_text(json.dumps(changed))
            later = build_manifest(current, structured, allow_small_fixtures=True, nhi_rules=path)
            self.assertNotEqual(manifest["data_sha256"], later["data_sha256"])
            path.write_text('{}')
            with self.assertRaises(ValueError):
                build_manifest(current, structured, allow_small_fixtures=True, nhi_rules=path)
