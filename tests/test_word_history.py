import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools.nhi import word_history as h


class WordHistoryTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.root = Path(self.dir.name)
        minimum = patch.object(h, "MIN_RULES_TEXT_CHARS", 1)
        minimum.start()
        self.addCleanup(minimum.stop)
        self.text = "通則內容\n第1節 藥物\n" + "".join(f"1.{i}.測試\n條件 {i}\n" for i in range(1, 102))
        self.first = self.meta(self.text, 1)
        h.record(self.root, self.text, self.first, None)

    def meta(self, text, day):
        return dict(text_chars=len(text), version_date=f"2026-11-{day:02d}", docx_sha256=h.sha(str(day)))

    def test_append_new_modify_remove_and_download(self):
        new = self.text.replace("1.1.測試", "1.1.改變").replace("1.2.測試", "1.108.新增")
        second = self.meta(new, 2)
        h.record(self.root, new, second, {"meta": self.first})
        out = self.root / "out"
        self.assertEqual(h.publish_history(self.root, {"meta": second}, out), 2)
        self.assertEqual((out / "versions/2026-11-01.txt").read_text(), self.text)
        self.assertEqual((out / "versions/2026-11-02.txt").read_text(), new)
        pairs = json.loads((out / "versions/2026-11-02.json").read_text())["pairs"]
        self.assertEqual([c["kind"] for c in pairs], ["修改", "新增", "移除"])
        self.assertEqual(pairs[0]["before"], "1.1.測試\n條件 1\n")
        self.assertEqual(pairs[0]["highlights"][1], [[0, 7]])
        self.assertEqual(pairs[1]["before"], "")
        self.assertEqual(pairs[2]["after"], "")
        self.assertNotIn("effective", pairs[0])
        self.assertNotIn("posted", pairs[0])

    def test_same_version_idempotent_and_whitespace(self):
        h.record(self.root, self.text, self.first, {"meta": self.first})
        text = self.text.replace("條件 1", "條件   1")
        h.record(self.root, text, self.meta(text, 2), {"meta": self.first})
        versions, _ = h.read_history(self.root)
        self.assertEqual([v["changes"] for v in versions], [[], []])
        with self.assertRaises(ValueError):
            h.record(self.root, self.text, self.first, None)

    def test_no_replacement_on_mismatch_or_loss(self):
        for text, meta in [(self.text, dict(self.first, docx_sha256=h.sha("replaced"))),
                           (self.text[:200], self.meta(self.text[:200], 2))]:
            with self.assertRaises(ValueError):
                h.record(self.root, text, meta, {"meta": self.first})
        self.assertEqual(len(h.read_history(self.root)[0]), 1)
        (self.root / "versions/2026-11-01.txt").write_text("corrupt")
        with self.assertRaises(ValueError):
            h.read_history(self.root)

    def test_index_tampering_rejected(self):
        p = self.root / "word-history.json"
        versions = json.loads(p.read_text())
        versions[0]["changes"] = [{"kind": "新增", "chapter": "1.2"}]
        p.write_text(json.dumps(versions))
        with self.assertRaises(ValueError):
            h.read_history(self.root)

    def test_scope_independent_of_item_coverage_and_appendices(self):
        text = "前文\n9.2.標題\n9.2.1.子章\n附表一 範例\n9.2.1.舊版"
        parts = h.sections(text)
        self.assertEqual(parts["9.2.1"], "9.2.1.子章\n")
        self.assertEqual(list(parts), ["通則", "9.2", "9.2.1", "附表"])
        self.assertEqual(h.differences(parts, h.sections(text.replace("子章", "修改"))),
                         [{"chapter": "9.2.1", "kind": "修改"}])
        with self.assertRaises(ValueError):
            h.sections("1.1.a\n1.1.b")
