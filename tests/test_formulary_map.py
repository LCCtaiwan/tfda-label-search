"""All formulary, NHIA and TFDA records in this module are synthetic."""

from contextlib import redirect_stdout
import csv
from datetime import date
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from tools.inserts.tfda_structured import NoDocumentError
from tools.pipeline.fetch_structured import fetch_batch
from tools.pipeline.formulary_map import (
    FIELDS, coverage, priority_licenses, read_mapping, render_markdown, update_mapping, write_mapping,
)
from tools.pipeline.formulary_priority import file_priority
from tools.pipeline.static_release import license_code
from tools.sources import official


ROOT = Path(__file__).resolve().parents[1]
A, B, C, D, E = [f"衛部藥製字第99000{i}號" for i in range(1, 6)]
TODAY = date(2026, 12, 4)
HOSPITAL_FIELDS = ("批價碼", "藥名", "健保價", "ATC碼", "狀態", "其他欄")


def csv_bytes(fields, rows):
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=fields, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue().encode("utf-8")


def hospital(code="SYNTH-001", name="Fictactive (Fictbrand) 5mg", price="10", atc="A99ZZ01", status="啟用"):
    return dict(zip(HOSPITAL_FIELDS, (code, name, price, atc, status, "ignored synthetic field")))


def mapping(code="SYNTH-001", kind="藥證", number=A, reason="人工確認", name="合成名稱", candidates=""):
    return dict(zip(FIELDS, (code, name, kind, number, reason, candidates, "2026-12-01")))


def nhi(number=A, name="Fictbrand 5mg Tablet", price="10", ingredient="Fictactive", atc="A99ZZ01", start="2020-01-01", end=""):
    return {"藥品代號": "SYNTH" + license_code(number), "藥品英文名稱": name, "藥品中文名稱": "合成品名",
            "成分": ingredient, "支付價": price, "有效起日": start, "有效迄日": end, "ATC代碼": atc,
            "分類分組名稱": "合成分類", "藥品代碼超連結": "https://lmspiq.fda.gov.tw/web/DRPIQ/DRPIQ1000?licId=" + license_code(number)}


def sources(root, items=None, names=None, revoked=()):
    root.mkdir(parents=True, exist_ok=True)
    names = names or {A: "Fictbrand 5mg Tablet", B: "Otherbrand 5mg Tablet", C: "Thirdbrand 5mg Tablet"}
    licenses = [{"許可證字號": number, "註銷狀態": "已註銷" if number in revoked else "",
                 "中文品名": "合成品名", "英文品名": name, "通關簽審文件編號": license_code(number)}
                for number, name in names.items()]
    (root / "licenses.raw").write_text(json.dumps(licenses, ensure_ascii=False), encoding="utf-8")
    items = items if items is not None else [nhi()]
    (root / "nhi_items.raw").write_bytes(csv_bytes(tuple(items[0]), items))


class FormularyMapTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.source = self.root / "source"
        sources(self.source)

    def update(self, rows, existing=()):
        return update_mapping(csv_bytes(HOSPITAL_FIELDS, rows), existing, self.source, TODAY)

    def test_csv_roundtrip_utf8_stable_sort_and_existing_rows_unchanged(self):
        existing = [mapping("SYNTH-Z", name="合成,品名\n保留原文"), mapping("SYNTH-A", "待確認", "", "Claude 判讀")]
        path = self.root / "mapping.csv"
        write_mapping(path, existing)
        self.assertEqual(read_mapping(path), list(reversed(existing)))
        first = path.read_bytes()
        write_mapping(path, reversed(existing))
        self.assertEqual(path.read_bytes(), first)
        rows, report = self.update([hospital("SYNTH-Z", "Changed", "99"), hospital("SYNTH-A"), hospital("SYNTH-N"), hospital("SYNTH-OFF", status="停用")], existing)
        by_code = {row["批價碼"]: row for row in rows}
        for row in existing:
            self.assertEqual(by_code[row["批價碼"]], row)
        self.assertEqual(len(rows), 3)
        self.assertEqual(report, {"total": 3, "added": 1, "disabled": 1})
        again, report = self.update([hospital("SYNTH-N")], rows)
        self.assertEqual(again, rows)
        self.assertEqual(report["added"], 0)

    def test_three_matching_stages(self):
        cases = [
            (hospital(name="Fictbrand 5mg", price="10.00"), A),
            (hospital(name="Fictactive（Fictbrand）5mg", price="99"), A),
            (hospital(name="Otheractive (Otherbrand) 5mg", price="99"), B),
        ]
        for item, expected in cases:
            with self.subTest(name=item["藥名"]):
                rows, _ = self.update([item])
                self.assertEqual(rows[0]["對應"], "藥證")
                self.assertEqual(rows[0]["許可證字號"], expected)
                self.assertEqual(rows[0]["更新日"], TODAY.isoformat())

    def test_scoring_word_overlap_dose_atc_and_current_dates(self):
        cases = [
            ([nhi(A, "Fictbrand Extendedword 5mg"), nhi(B, "Fictbrand 5mg")], hospital(name="Fictbrand Extendedword 5mg"), A),
            ([nhi(A, "Fictbrand 5mg"), nhi(B, "Fictbrand 10mg")], hospital(name="Fictbrand 10mg"), B),
            ([nhi(A, atc="A99ZZ99"), nhi(B, "Fictbrand 5mg", atc="B99ZZ01")], hospital(name="Fictbrand 5mg"), A),
            ([nhi(A, end="2025-01-01"), nhi(B, "Fictbrand 5mg")], hospital(name="Fictbrand 5mg"), B),
        ]
        for items, item, expected in cases:
            with self.subTest(expected=expected, items=items):
                sources(self.source, items=items)
                self.assertEqual(self.update([item])[0][0]["許可證字號"], expected)

    def test_historical_prices_and_multiple_rows_per_license(self):
        sources(self.source, items=[nhi(price="10", end="2020-01-01"), nhi(price="11")])
        self.assertEqual(self.update([hospital(price="10")])[0][0]["許可證字號"], A)
        sources(self.source, items=[nhi(), nhi()])
        self.assertEqual(self.update([hospital()])[0][0]["許可證字號"], A)

    def test_same_price_ambiguity_revoked_and_missing_license_remain_pending(self):
        names = {number: "Fictbrand 5mg Tablet" for number in (A, B, C, D, E)}
        sources(self.source, items=[nhi(number) for number in names], names=names)
        row = self.update([hospital()])[0][0]
        self.assertEqual(row["對應"], "待確認")
        self.assertEqual(row["許可證字號"], "")
        self.assertEqual(len(row["候選"].split("；")), 4)
        sources(self.source, revoked={A})
        self.assertEqual(self.update([hospital()])[0][0]["候選"], A)
        self.assertEqual(self.update([hospital()])[0][0]["對應"], "待確認")
        sources(self.source, names={B: "Otherbrand"})
        row = self.update([hospital()])[0][0]
        self.assertEqual((row["對應"], row["候選"]), ("待確認", A))

    def test_generic_and_ingredient_words_are_not_product_brands(self):
        for name in ("Unrelated (Tablet Injection vial)", "Unrelated (Fictactive)", "Unrelated (Unknownbrand)"):
            with self.subTest(name=name):
                row = self.update([hospital(name=name, price="99")])[0][0]
                self.assertEqual((row["對應"], row["候選"]), ("待確認", ""))

    def test_not_applicable_rules(self):
        for name in ("合成透析液", "TPN synthetic", "合成試驗用藥", "合成酒精", "合成蒸餾水", "合成沖洗用", "計價項目", "一般藥", "高貴特殊藥", "自備藥", "自主管理醫囑"):
            with self.subTest(name=name):
                row = self.update([hospital(name=name)])[0][0]
                self.assertEqual((row["對應"], row["判定依據"], row["許可證字號"]), ("不適用", "不適用", ""))

    def test_priority_excludes_terminal_statuses_and_deduplicates(self):
        rows = [mapping("SYNTH-A", number=A), mapping("SYNTH-B", number=B), mapping("SYNTH-C", number=C),
                mapping("SYNTH-D", "待確認", ""), mapping("SYNTH-E", "無藥證", ""), mapping("SYNTH-F", number=C)]
        state = {"items": {A: {"status": "downloaded"}, B: {"status": "no_document"}}}
        self.assertEqual(priority_licenses(rows, state), [C])
        for status in ("failed", "unqueryable", "pending_per_license"):
            state["items"][C] = {"status": status}
            self.assertEqual(priority_licenses(rows, state), [C])

    def test_coverage_all_categories_invalid_license_overrides_old_download(self):
        rows = [mapping(f"SYNTH-{i}", kind, number) for i, (kind, number) in enumerate([
            ("藥證", A), ("藥證", B), ("無藥證", ""), ("不適用", ""), ("待確認", ""),
            ("藥證", C), ("藥證", D), ("藥證", E)])]
        rows += [mapping("SYNTH-DISABLED"), mapping("SYNTH-DISAPPEARED")]
        payload = csv_bytes(HOSPITAL_FIELDS, [hospital(f"SYNTH-{i}") for i in range(9)] + [hospital("SYNTH-DISABLED", status="停用")])
        state = {"items": {A: {"status": "downloaded"}, B: {"status": "no_document"}, D: {"status": "downloaded"}, E: {"status": "failed"}}}
        report = coverage(rows, payload, state, {A, B, C, E}, "synthetic-time")
        self.assertEqual(report["totals"], {"有電子仿單": 1, "食藥署無電子仿單": 1, "無藥證／不適用": 2,
                                          "缺口：待確認": 2, "缺口：尚未查詢": 2, "缺口：藥證無效": 1})
        self.assertEqual(report["gap_total"], 5)
        self.assertEqual(sum(report["totals"].values()), 9)
        self.assertEqual(report["gaps"][0]["批價碼"], "SYNTH-4")
        self.assertEqual(report["gaps"][2]["分類"], "缺口：藥證無效")
        self.assertIn("SYNTH-4", render_markdown(report))

    def test_zero_gaps_and_markdown_escaping(self):
        payload = csv_bytes(HOSPITAL_FIELDS, [hospital()])
        report = coverage([mapping()], payload, {"items": {A: {"status": "downloaded"}}}, {A}, "synthetic-time")
        self.assertEqual((report["gap_total"], report["gaps"]), (0, []))
        self.assertIn("目前沒有缺口", render_markdown(report))
        report = coverage([], csv_bytes(HOSPITAL_FIELDS, [hospital(name="合成|名\n<script>")]), {"items": {}}, {A}, "synthetic-time")
        markdown = render_markdown(report)
        self.assertIn("合成&#124;名 &lt;script&gt;", markdown)
        self.assertNotIn("<script>", markdown)

    def test_invalid_csv_and_mapping_fail_without_overwriting(self):
        path = self.root / "mapping.csv"
        write_mapping(path, [mapping()])
        previous = path.read_bytes()
        for rows in ([mapping(), mapping()], [mapping(kind="invalid")]):
            with self.assertRaises(ValueError):
                write_mapping(path, rows)
            self.assertEqual(path.read_bytes(), previous)
        for payload in (b"private,value\nSYNTH,invalid\n", csv_bytes(HOSPITAL_FIELDS, []),
                        csv_bytes(HOSPITAL_FIELDS, [hospital(), hospital()])):
            with self.assertRaises(ValueError):
                update_mapping(payload, [mapping()], self.source, TODAY)

    def test_cli_roundtrip_counts_only_and_no_private_details_on_failure(self):
        mapping_path = self.root / "private/mapping.csv"
        write_mapping(mapping_path, [])
        formulary = self.root / "formulary.csv"
        formulary.write_bytes(csv_bytes(HOSPITAL_FIELDS, [hospital(name="Fictactive (Fictbrand) 5mg")]))
        state_path = self.root / "state.json"
        common = ["--formulary", str(formulary), "--mapping", str(mapping_path), "--source-dir", str(self.source), "--state", str(state_path)]
        priority_path = self.root / "priority.txt"
        def cli(command, extra):
            return subprocess.run([sys.executable, "-m", "tools.pipeline.formulary_map", command, *common, *extra],
                                  cwd=ROOT, capture_output=True, text=True)
        result = cli("update", ["--priority-file", str(priority_path)])
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), {"total": 1, "added": 1, "disabled": 0, "priority": 1})
        self.assertEqual(priority_path.read_text(), A + "\n")
        output, markdown = self.root / "coverage.json", self.root / "coverage.md"
        result = cli("coverage", ["--output-json", str(output), "--output-markdown", str(markdown)])
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["gap_total"], 1)
        self.assertEqual(json.loads(output.read_text())["gaps"][0]["批價碼"], "SYNTH-001")
        before = mapping_path.read_bytes(), output.read_bytes(), markdown.read_bytes()
        formulary.write_bytes(b"private data: SYNTH-001,Fictbrand\n")
        result = cli("update", ["--priority-file", str(priority_path)])
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout, "")
        self.assertIn("ValueError", result.stderr)
        for token in ("SYNTH-001", "Fictbrand", "private data", str(self.root), "Traceback"):
            self.assertNotIn(token, result.stderr)
        self.assertEqual((mapping_path.read_bytes(), output.read_bytes(), markdown.read_bytes()), before)

    def test_explicit_priority_file_preserves_existing_order_and_handles_missing_file(self):
        path = self.root / "priority.txt"
        original = [B, A, C]
        with patch.dict(os.environ, {"FORMULARY_PRIORITY_FILE": str(path)}):
            self.assertEqual(file_priority(original), original)
            path.write_text(C + "\n" + A + "\n" + C + "\nnot-in-queue\n", encoding="utf-8")
            self.assertEqual(file_priority(original), [A, C, B])
        with patch.dict(os.environ, {"FORMULARY_PRIORITY_FILE": ""}):
            self.assertEqual(file_priority(original), original)

    def test_file_priority_runs_after_status_and_name_priority_without_persisting_rows(self):
        path = self.root / "priority.txt"
        path.write_text(B + "\n", encoding="utf-8")
        for exists in (True, False):
            with self.subTest(exists=exists):
                output = self.root / str(exists)
                output.mkdir()
                (output / "state.json").write_text(json.dumps({"schema_version": 1, "items": {A: {"status": "pending_per_license"}}}))
                calls = []
                def fetch(query):
                    calls.append(query.license_code)
                    raise NoDocumentError("synthetic no document")
                env = {"FORMULARY_PRIORITY_FILE": str(path if exists else self.root / "missing")}
                with patch.dict(os.environ, env), patch("tools.pipeline.fetch_structured.optional_priority", return_value=[C, B, A]), redirect_stdout(io.StringIO()):
                    fetch_batch(self.source / "licenses.raw", output, max_items=3, request_delay=0, fetch=fetch)
                expected = [B, A, C] if exists else [A, C, B]
                self.assertEqual(calls, [license_code(number) for number in expected])
                self.assertNotIn("SYNTH-", (output / "state.json").read_text())


if __name__ == "__main__":
    unittest.main()
