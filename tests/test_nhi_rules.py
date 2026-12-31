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
SOURCE = json.loads((Path(__file__).resolve().parents[1] / "tools/nhi/rules_source.json").read_text())


class NhiRulesTests(unittest.TestCase):
    def test_exact_chapter_boundary_children_and_verbatim_text(self):
        text = (FIXTURES / "chapters.txt").read_text()
        chapters, missing = builder.extract_chapters(text, {"1.1", "1.10", "9.26", "8.1"})
        self.assertEqual(missing, ["8.1"])
        self.assertEqual(chapters["1.1"]["text"], text[:text.index("1.10")].rstrip("\n"))
        self.assertIn("1.1.1 子章節", chapters["1.1"]["text"])
        self.assertNotIn("9.27", chapters["9.26"]["text"])
        self.assertNotIn("1.10", chapters["1.1"]["text"])

    def test_first_occurrence_and_parent_fallback_keep_source_mapping(self):
        text = "9.26.Title\nCurrent rule\n9.27.Next\nNext rule\n9.26.Title\nOld appendix"
        chapters, missing = builder.extract_chapters(text, {"9.26", "9.26.1", "8.999"})
        self.assertEqual(missing, ["8.999"])
        self.assertEqual(chapters["9.26"]["text"], "9.26.Title\nCurrent rule")
        self.assertEqual(chapters["9.26.1"]["text"], chapters["9.26"]["text"])
        self.assertEqual(chapters["9.26.1"]["matchedChapter"], "9.26")
        self.assertEqual(chapters["9.26"]["matchedChapter"], "")
        self.assertEqual(builder.chapter_tokens("9.26.、 1.1；9.26"), ["9.26", "1.1"])
        with self.assertRaises(ValueError):
            builder.chapter_tokens("9.26 未知")

    def test_real_heading_regressions_exclude_doses_ages_and_old_appendix(self):
        text = (FIXTURES / "heading-regressions.txt").read_text()
        headings = [match[1] for match in builder.HEADING.finditer(text)]
        for fake in ["0.2", "0.3", "0.4", "0.5"]:
            self.assertNotIn(fake, headings)
        for number in ["2.5", "2.18", "3.1", "3.2", "4.1", "8.1"]:
            self.assertEqual(headings.count(number), 1, number)
        chapters, missing = builder.extract_chapters(text, {"2.5", "2.18", "3.1", "3.2", "4.1", "8.1", "9.32.1", "9.32.2"})
        self.assertEqual(missing, [])
        self.assertIn("2.5.(刪除)", chapters["2.5"]["text"])
        self.assertIn("115/2/1", chapters["9.32.1"]["text"])
        self.assertIn("113/6/1", chapters["9.32.2"]["text"])
        self.assertNotIn("Nilotinib200mg", chapters["9.32.1"]["text"])
        for body in ["2.5毫克/公斤/天", "0.2×（___）", "2.5xULN", "3.1歲以下…", "8.1~7項規定…"]:
            self.assertIsNone(builder.HEADING.match(body), body)

    def test_real_heading_with_tab_before_dot(self):
        # 健保署 Word 原文：章號與句點之間夾 tab（7.1\t.消化性潰瘍用藥）
        text = "7.1\t.消化性潰瘍用藥：\n1.藥品種類：\n7.2.其他\n"
        chapters, missing = builder.extract_chapters(text, {"7.1"})
        self.assertEqual(missing, [])
        self.assertIn("消化性潰瘍用藥", chapters["7.1"]["text"])
        self.assertNotIn("7.2.其他", chapters["7.1"]["text"])

    def test_calendar_dates_regression_and_pdf_newer_are_rejected(self):
        for invalid in ["115.2.30", "115.13.1", "2026-07-23", "", "115.0.1"]:
            with self.subTest(invalid=invalid), self.assertRaises((ValueError, RuntimeError)):
                updater.version_key(invalid)
        self.assertEqual(updater.assess_source_versions("115.7.23", "115.7.22", "115.7.20", word_file_version="115.7.23"), "ready")
        with self.assertRaisesRegex(RuntimeError, "倒退"):
            updater.assess_source_versions("115.7.23", "115.7.23", "115.7.24", word_file_version="115.7.23")
        with self.assertRaisesRegex(RuntimeError, "新於"):
            updater.assess_source_versions("115.7.23", "115.7.24", "115.7.20", word_file_version="115.7.23")

    def test_fixed_source_and_redirect_allowlist(self):
        self.assertNotEqual(SOURCE["rulesDocx"], SOURCE["rulesPage"])
        self.assertTrue(SOURCE["rulesDocx"].endswith(".docx"))
        self.assertTrue(SOURCE["rulesPdf"].endswith(".pdf"))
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
                updater.update_rules(path, SOURCE, expected_chapters={"1.1"},
                                     fetch=Mock(side_effect=RuntimeError("fixture download failure")))
            self.assertEqual(path.read_bytes(), prior)
            with self.assertRaisesRegex(RuntimeError, "同版內容"):
                self.run_mock_update(path)
            self.assertEqual(path.read_bytes(), prior)

    def run_mock_update(self, path, *, version="115.7.23", text=None, expected=None,
                        modified=None, pdf_header=None, pdf_date=None,
                        source=SOURCE, archive=False, docx_sha="c" * 64, pdf_sha="d" * 64):
        # Mock only transport/document inspectors; splitting/validation/atomic write are real.
        def fetch(url, target, **kwargs):
            self.assertIn(url, {SOURCE["rulesDocx"], SOURCE["rulesPdf"]})
            target.write_text("fixture")
            return url, ""
        if text is None:
            text = "\n".join(f"1.{i}. Title\n原文條文。" for i in range(1, 101))
        with patch.object(updater, "inspect_rules_docx", return_value={"printedVersion": version, "modifiedVersion": modified or version, "sha256": docx_sha}), \
             patch.object(updater, "inspect_rules_pdf", return_value={"metadataVersion": pdf_date or modified or version, "sha256": pdf_sha}), \
             patch.object(updater, "detect_rules_version", return_value=pdf_header or version), \
             patch.object(builder, "extract_docx_text", return_value=text):
            return updater.update_rules(path, source, fetch=fetch, archive=archive, expected_chapters=expected if expected is not None else {f"1.{i}" for i in range(1, 101)})

    def test_reviewed_same_version_exact_transition_and_rerun(self):
        from tools.nhi import word_history as history
        with tempfile.TemporaryDirectory() as directory, patch.object(history, "MIN_RULES_TEXT_CHARS", 1):
            path = Path(directory) / "rules.json"
            old = "通則\n" + "\n".join(f"1.{i}. Title\n原文 (113/2/1)。" for i in range(1, 101))
            earlier = old.replace("1.2. Title", "1.2. Previous")
            self.run_mock_update(path, version="115.7.22", text=earlier, archive=True, docx_sha="a"*64, pdf_sha="b"*64)
            self.run_mock_update(path, text=old, archive=True)
            new = old.replace("原文 (113/2/1)。", "原文 (113/2/1、116/1/1)。", 1)
            review = dict(version_date="2026-07-23", reviewed_at="2026-07-24",
                          previous_docx_sha256="c"*64, previous_pdf_sha256="d"*64,
                          previous_text_sha256=history.sha(old), new_docx_sha256="e"*64,
                          new_pdf_sha256="f"*64, new_text_sha256=history.sha(new),
                          changes=[{"chapter":"1.1","kind":"修改"}], reason="fixture review")
            source = {**SOURCE, "sameVersionReviews": [review]}
            paths = [path, path.parent/"word-history.json", path.parent/"versions/2026-07-23.txt"]
            before = [p.read_bytes() for p in paths]
            # Unknown new Word/PDF, duplicate approval, wrong full-text hash,
            # wrong scope, no archived prior text, or incomplete chapters all fail closed.
            cases = [
                dict(source=SOURCE), dict(docx_sha="0"*64), dict(pdf_sha="0"*64),
                dict(source={**source,"sameVersionReviews":[review,review]}),
                dict(text=new+"\n意外修改"), dict(archive=False),
                dict(source={**source,"sameVersionReviews":[{**review,"previous_text_sha256":"0"*64}]}),
                dict(source={**source,"sameVersionReviews":[{**review,"changes":[]}]}),
                dict(expected={"8.999"}), dict(pdf_header="115.7.24"),
            ]
            for changes in cases:
                kwargs = dict(source=source, text=new, archive=True, docx_sha="e"*64, pdf_sha="f"*64)
                kwargs.update(changes)
                with self.subTest(changes=changes), self.assertRaises((RuntimeError, ValueError)):
                    self.run_mock_update(path, **kwargs)
                self.assertEqual([p.read_bytes() for p in paths], before)
            meta = self.run_mock_update(path, source=source, text=new, archive=True, docx_sha="e"*64, pdf_sha="f"*64)
            self.assertEqual(meta["same_version_review"], review)
            self.assertEqual(meta["version_date"], "2026-07-23")
            versions, _ = history.read_history(path.parent, builder.read_rules(path))
            self.assertEqual(len(versions), 2)
            self.assertEqual(versions[-1]["changes"], [{"chapter":"1.1","kind":"修改"},{"chapter":"1.2","kind":"修改"}])
            self.assertEqual((path.parent/"versions/2026-07-22.txt").read_text(), earlier)
            self.assertEqual(paths[2].read_text(), new)
            # Same approved bytes remain idempotent, but any later uncontrolled
            # hash change or rollback to the old same-date files stays blocked.
            repeat = self.run_mock_update(path, source=source, text=new, archive=True, docx_sha="e"*64, pdf_sha="f"*64)
            self.assertEqual(repeat["same_version_review"], review)
            self.assertEqual(len(history.read_history(path.parent, builder.read_rules(path))[0]), 2)
            with self.assertRaisesRegex(RuntimeError, "同版內容"):
                self.run_mock_update(path, source=source, text=old, archive=True)

            # A second, independently reviewed revision of the same printed
            # edition must start from the CURRENT accepted fingerprints.
            restored = new.replace("1.3. Title\n原文 (113/2/1)。", "1.3. Title\n原文 (113/2/1)。\n既有限制。")
            second = dict(version_date="2026-07-23", reviewed_at="2026-07-25",
                          previous_docx_sha256="e"*64, previous_pdf_sha256="f"*64,
                          previous_text_sha256=history.sha(new), new_docx_sha256="1"*64,
                          new_pdf_sha256="2"*64, new_text_sha256=history.sha(restored),
                          changes=[{"chapter":"1.3","kind":"修改"}], reason="second fixture review")
            chained = {**SOURCE, "sameVersionReviews": [review, second]}
            updated = self.run_mock_update(path, source=chained, text=restored, archive=True,
                                           docx_sha="1"*64, pdf_sha="2"*64)
            self.assertEqual(updated["same_version_review"], second)
            records, _ = history.read_history(path.parent, builder.read_rules(path))
            self.assertEqual(len(records), 2)
            self.assertEqual(records[-1]["changes"], [
                {"chapter":"1.1","kind":"修改"}, {"chapter":"1.2","kind":"修改"},
                {"chapter":"1.3","kind":"修改"}])
            before = [p.read_bytes() for p in paths]
            with self.assertRaisesRegex(RuntimeError, "同版內容"):
                self.run_mock_update(path, source=chained, text=new, archive=True,
                                     docx_sha="e"*64, pdf_sha="f"*64)
            self.assertEqual([p.read_bytes() for p in paths], before)

    def test_word_header_split_runs_and_conflicting_versions(self):
        with tempfile.TemporaryDirectory() as directory:
            with zipfile.ZipFile(Path(directory) / "test.docx", "w") as archive:
                header = ('<w:hdr xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
                          '<w:t>（115．07.</w:t><w:t>23 更新）</w:t></w:hdr>')
                archive.writestr("word/header1.xml", header)
                self.assertEqual(updater.docx_header_version(archive), "115.7.23")
                archive.writestr("word/header2.xml", header.replace("23 更新", "22 更新"))
                with self.assertRaisesRegex(RuntimeError, "不一致"):
                    updater.docx_header_version(archive)

    def test_pdf_header_does_not_use_body_dates(self):
        with patch.object(updater.subprocess, "run") as run:
            for text in ["第一頁\n(115.7.23更新)", "(115.7.23更新)\f(115.7.24更新)"]:
                run.return_value.stdout = text.encode()
                with self.assertRaisesRegex(RuntimeError, "頁首"):
                    updater.detect_rules_version(Path("1150723.pdf"))

    def test_publication_day_and_modification_day_are_separate(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "rules.json"
            meta = self.run_mock_update(path, modified="115.7.22")
            self.assertEqual(meta["version_date"], "2026-07-23")
            self.assertEqual(meta["docx_modified_version"], "115.7.22")
            self.assertEqual(meta["pdf_metadata_version"], "115.7.22")
            saved = path.read_bytes()
            for args in [dict(pdf_header="115.7.22"), dict(pdf_header="115.7.24"),
                         dict(modified="115.7.22", pdf_date="115.7.23"),
                         dict(version="199.7.23"), dict(modified="199.7.23")]:
                with self.subTest(args=args), self.assertRaises(RuntimeError):
                    self.run_mock_update(path, **args)
                self.assertEqual(path.read_bytes(), saved)

    def test_fixed_download_uses_only_item_chapters_not_every_heading(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "rules.json"
            text = "0.2×（___）\n" + "\n".join(f"1.{i}. Title\n原文條文。" for i in range(1, 101))
            text += "\n9.99.Not listed by NHI items\nThis is not a required chapter."
            self.run_mock_update(path, text=text)
            payload = builder.read_rules(path)
            self.assertEqual(len(payload["chapters"]), 100)
            self.assertNotIn("9.99", payload["chapters"])
            self.assertNotIn("0.2", payload["chapters"])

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
