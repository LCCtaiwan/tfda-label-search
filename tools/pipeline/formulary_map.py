"""Maintain private formulary mappings; command output contains counts only."""

from __future__ import annotations

import argparse
from collections.abc import Callable
from collections import defaultdict
import csv
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
import io
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import unicodedata
from zoneinfo import ZoneInfo

from tools.pipeline import hospital_lookup
from tools.pipeline.formulary_priority import BRACKETED, english_tokens
from tools.pipeline.static_release import LICENSE_PREFIX_CODES, active_catalog, atomic_json, license_code
from tools.sources import official


FIELDS = ("批價碼", "院內藥名", "對應", "許可證字號", "判定依據", "候選", "更新日")
FORMULARY_FIELDS = {"批價碼", "藥名", "健保價", "ATC碼", "狀態"}
KINDS = {"藥證", "待確認", "無藥證", "不適用"}
TERMINAL = {"downloaded", "no_document"}
CATEGORIES = (
    "有電子仿單", "食藥署無電子仿單", "無藥證／不適用",
    "缺口：待確認", "缺口：尚未查詢", "缺口：藥證無效",
)
GENERIC = {"tab", "tabs", "cap", "caps", "inj", "vial", "vials", "amp", "ampoule",
           "infusion", "powder", "film", "coated", "suspension", "sterile", "for", "and",
           "with", "water", "mg", "mcg", "ml", "gm", "iu"}
NOT_APPLICABLE = re.compile(
    r"透析液|透析[用溶]液|\b(?:TPN|dialysate)\b|試驗用藥|臨床試驗|酒精|蒸餾水|沖洗用|"
    r"計價項目|(?:一般|高貴).*藥|自備藥|自主管理醫囑", re.I,
)


def _csv_rows(payload: bytes, fields) -> list[dict]:
    reader = csv.DictReader(io.StringIO(payload.decode("utf-8-sig")))
    if not set(fields).issubset(reader.fieldnames or []):
        raise ValueError("CSV 必要欄位缺少")
    rows = list(reader)
    if any(None in row or any(row.get(key) is None for key in fields) for row in rows):
        raise ValueError("CSV 列格式錯誤")
    return rows


def _mapping_rows(rows) -> list[dict]:
    result, seen = [], set()
    for row in rows:
        if (not all(isinstance(row.get(key), str) for key in FIELDS)
                or not row["批價碼"].strip() or row["批價碼"] in seen
                or row["對應"] not in KINDS
                or (row["對應"] == "藥證" and not license_code(row["許可證字號"]))):
            raise ValueError("對照表格式錯誤或批價碼重複")
        seen.add(row["批價碼"])
        result.append({key: row[key] for key in FIELDS})
    return result


def read_mapping(path: Path) -> list[dict]:
    return _mapping_rows(_csv_rows(Path(path).read_bytes(), FIELDS))


def _atomic_text(path: Path, value: str) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", newline="", dir=path.parent, delete=False) as handle:
        temporary = Path(handle.name)
        try:
            handle.write(value)
        except BaseException:
            temporary.unlink(missing_ok=True)
            raise
    try:
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def write_mapping(path: Path, rows) -> None:
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=FIELDS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(sorted(_mapping_rows(rows), key=lambda row: row["批價碼"]))
    _atomic_text(path, output.getvalue())


def _formulary(payload: bytes) -> list[dict]:
    rows = _csv_rows(payload, FORMULARY_FIELDS)
    seen = set()
    for row in rows:
        row["批價碼"] = row["批價碼"].strip()
        if not row["批價碼"] or row["批價碼"] in seen:
            raise ValueError("院內表批價碼空白或重複")
        seen.add(row["批價碼"])
    if not rows:
        raise ValueError("院內表為空")
    return rows


def _tokens(value: str) -> set[str]:
    return english_tokens(value) - GENERIC


def _price(value: str) -> Decimal | None:
    try:
        number = Decimal(unicodedata.normalize("NFKC", value).strip().replace(",", ""))
        return number if number.is_finite() and number >= 0 else None
    except InvalidOperation:
        return None


def _doses(value: str) -> set[Decimal]:
    return {Decimal(item) for item in re.findall(r"(?<![\w.])\d+(?:\.\d+)?", unicodedata.normalize("NFKC", value))}


def _number_from_code(code: str) -> str:
    # Share the canonical prefix table and forward conversion with static_release.
    for prefix, digits in LICENSE_PREFIX_CODES.items():
        if code.startswith(digits):
            number = f"{prefix}字第{code[2:]}號"
            if license_code(number) == code:
                return number
    return ""


def update_mapping(formulary_csv: bytes, mapping_rows, source_dir: Path, today,
                   lookup: Callable[[], dict] | None = None) -> tuple[list[dict], dict]:
    hospital = _formulary(formulary_csv)
    rows = _mapping_rows(mapping_rows)
    known = {row["批價碼"] for row in rows}
    new = [row for row in hospital if row["狀態"].strip() != "停用" and row["批價碼"] not in known]
    report = {"total": len(rows), "added": 0, "disabled": sum(row["狀態"].strip() == "停用" for row in hospital),
              "lookup": "unused"}
    if not new:
        return rows, report
    today = date.fromisoformat(str(today))
    licenses = official.build_bundle("licenses", (source_dir / "licenses.raw").read_bytes(), allow_small=True)
    nhi = official.build_bundle("nhi_items", (source_dir / "nhi_items.raw").read_bytes(), allow_small=True)["records"]
    active = active_catalog(licenses)
    active_codes = {license_code(number): number for number in active if license_code(number)}
    by_code = {license_code(row["許可證字號"]): row["許可證字號"] for row in licenses["records"]}
    ingredients = set().union(*(_tokens(item["ingredient_text"]) for item in nhi))
    ingredient_words = defaultdict(set)
    ingredient_path = source_dir / "ingredients.raw"
    if ingredient_path.exists():
        bundle = official.build_bundle("ingredients", ingredient_path.read_bytes(), allow_small=True)
        for item in bundle["records"]:
            ingredient_words[license_code(item["license_no"])].update(_tokens(item["ingredient_name"]))
    prices, nhi_words, license_words = defaultdict(list), defaultdict(list), defaultdict(set)
    for item in nhi:
        code = item["official_license_id"]
        ingredient_words[code].update(_tokens(item["ingredient_text"]))
        item["number"] = by_code.get(code) or _number_from_code(code)
        item["words"] = _tokens(item["drug_name_en"])
        if not item["number"]:
            continue
        price = _price(item["price"])
        if price is not None:
            prices[price].append(item)
        for word in item["words"]:
            nhi_words[word].append(item)
    for number, item in active.items():
        for word in _tokens(item["drug_name_en"]):
            license_words[word].add(number)

    lookup_rows = {}
    if lookup is not None:
        try:
            lookup_rows = lookup()
            if not isinstance(lookup_rows, dict) or any(
                not isinstance(key, str) or not isinstance(value, dict)
                or not all(isinstance(value.get(field), str) for field in ("license", "status"))
                for key, value in lookup_rows.items()
            ):
                raise ValueError("查詢頁資料格式錯誤")
        except Exception:
            lookup_rows = {}
            report["lookup"] = "failed"
        else:
            report.update(lookup="ok", lookup_used=0)

    def name_matches(name, number):
        words = _tokens(name)
        item = active[number]
        if words:
            return bool(words & (_tokens(item["drug_name_en"]) | ingredient_words[license_code(number)]))
        if re.search(r"[a-z]", unicodedata.normalize("NFKC", name), re.I):
            return False
        # Match contiguous Chinese pairs; punctuation must not join unrelated words.
        pairs = {run[i:i + 2] for run in re.findall(r"[\u3400-\u9fff]+", name) for i in range(len(run) - 1)}
        return any(pair in item["drug_name_zh"] for pair in pairs)

    def auto_match(row):
        name = row["藥名"]
        words = _tokens(name)
        brands = _tokens(" ".join(BRACKETED.findall(name))) - ingredients - _tokens(BRACKETED.sub(" ", name))
        doses = _doses(name)
        atc = row["ATC碼"].strip().upper()[:5]
        candidates = {}

        def ranked(items, tokens):
            scores = {}
            for item in items:
                overlap = tokens & item["words"]
                if not overlap:
                    continue
                other_doses = _doses(item["drug_name_en"])
                score = (len(overlap), len(doses & other_doses) - len(doses - other_doses),
                         int(bool(atc) and item["atc_code"].upper().startswith(atc)),
                         int((not item["effective_from"] or item["effective_from"] <= today.isoformat())
                             and (not item["effective_until"] or item["effective_until"] >= today.isoformat())))
                number = item["number"]
                scores[number] = max(scores.get(number, score), score)
            return scores

        stages = (
            lambda: ranked(prices.get(_price(row["健保價"]), ()), words),
            lambda: ranked((item for word in sorted(brands) for item in nhi_words[word]), brands),
            lambda: {number: (len(brands & _tokens(active[number]["drug_name_en"])), 0, 0, 0)
                     for word in sorted(brands) for number in license_words[word]},
        )
        for stage in stages:
            scores = stage()
            candidates.update(scores)
            if not scores:
                continue
            best = max(scores.values())
            winners = [number for number, score in scores.items() if score == best]
            if len(winners) == 1:
                number = winners[0]
                if number in active:
                    return "藥證", number, "自動比對", ""
                return "待確認", "", "無法判斷", number
        ordered = sorted(candidates, key=lambda number: (tuple(-v for v in candidates[number]), number))[:4]
        return "待確認", "", "無法判斷", "；".join(ordered)

    def match(row):
        if NOT_APPLICABLE.search(row["藥名"]):
            return "不適用", "", "不適用", ""
        registered = re.sub(r"\s+", "", lookup_rows.get(row["批價碼"], {}).get("license", ""))
        number = active_codes.get(license_code(registered))
        if number and name_matches(row["藥名"], number):
            report["lookup_used"] += 1
            return "藥證", number, "院內查詢", ""
        kind, matched, reason, candidates = auto_match(row)
        if registered:
            project_import = "專案進口" in registered
            note = "院內登載 " + ("專案進口" if project_import else registered)
            if number:
                note += "，與品名不符"
            candidates = "；".join(filter(None, (note, candidates)))
            if project_import and kind == "待確認":
                kind, matched, reason = "無藥證", "", "院內查詢"
                report["lookup_used"] += 1
        return kind, matched, reason, candidates

    for row in new:
        kind, number, reason, candidates = match(row)
        rows.append(dict(zip(FIELDS, (row["批價碼"], row["藥名"], kind, number, reason, candidates, today.isoformat()))))
    report.update(total=len(rows), added=len(new))
    return sorted(rows, key=lambda row: row["批價碼"]), report


def priority_licenses(rows, state) -> list[str]:
    return sorted({row["許可證字號"] for row in _mapping_rows(rows)
                   if row["對應"] == "藥證" and state.get("items", {}).get(row["許可證字號"], {}).get("status") not in TERMINAL})


def coverage(rows, formulary_csv, state, active_licenses, generated_at) -> dict:
    mapping = {row["批價碼"]: row for row in _mapping_rows(rows)}
    totals = dict.fromkeys(CATEGORIES, 0)
    gaps = []
    for item in sorted(_formulary(formulary_csv), key=lambda row: row["批價碼"]):
        if item["狀態"].strip() == "停用":
            continue
        row = mapping.get(item["批價碼"], {})
        number = row.get("許可證字號", "")
        kind = row.get("對應", "待確認")
        if kind in {"無藥證", "不適用"}:
            category = "無藥證／不適用"
        elif kind == "待確認":
            category = "缺口：待確認"
        elif number not in active_licenses:
            category = "缺口：藥證無效"
        else:
            status = state.get("items", {}).get(number, {}).get("status")
            category = {"downloaded": "有電子仿單", "no_document": "食藥署無電子仿單"}.get(status, "缺口：尚未查詢")
        totals[category] += 1
        if category.startswith("缺口："):
            gaps.append({"批價碼": item["批價碼"], "院內藥名": item["藥名"], "分類": category,
                         "許可證字號": number, "候選": row.get("候選", "")})
    return {"generated_at": generated_at, "totals": totals, "gap_total": len(gaps), "gaps": gaps}


def render_markdown(report) -> str:
    def cell(value):
        return str(value).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("|", "&#124;").replace("\r", " ").replace("\n", " ")

    lines = ["# 院內品項仿單覆蓋", "", f"更新時間：{cell(report['generated_at'])}", "",
             "| 分類 | 數量 |", "| --- | ---: |"]
    lines.extend(f"| {cell(key)} | {value} |" for key, value in report["totals"].items())
    lines.extend(["", f"缺口總數：{report['gap_total']}", ""])
    if report["gaps"]:
        fields = ("批價碼", "院內藥名", "分類", "許可證字號", "候選")
        lines.extend(["| " + " | ".join(fields) + " |", "| --- | --- | --- | --- | --- |"])
        lines.extend("| " + " | ".join(cell(row[key]) for key in fields) + " |" for row in report["gaps"])
    else:
        lines.append("目前沒有缺口。")
    return "\n".join(lines) + "\n"


def _state(path: Path) -> dict:
    if not path.exists():
        return {"items": {}}
    state = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(state, dict) or not isinstance(state.get("items"), dict):
        raise ValueError("查詢狀態格式錯誤")
    if any(not isinstance(item, dict) for item in state["items"].values()):
        raise ValueError("查詢狀態列格式錯誤")
    return state


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("update", "coverage"):
        command = sub.add_parser(name)
        command.add_argument("--formulary", type=Path, required=True)
        command.add_argument("--mapping", type=Path, required=True)
        command.add_argument("--source-dir", type=Path, required=True)
        command.add_argument("--state", type=Path, required=True)
        if name == "update":
            command.add_argument("--priority-file", type=Path, required=True)
        else:
            command.add_argument("--output-json", type=Path, required=True)
            command.add_argument("--output-markdown", type=Path, required=True)
    args = parser.parse_args()
    try:
        now = datetime.now(ZoneInfo("Asia/Taipei"))
        payload = args.formulary.read_bytes()
        rows, state = read_mapping(args.mapping), _state(args.state)
        if args.command == "update":
            url = os.environ.get("FORMULARY_LOOKUP_URL")
            options = {"lookup": lambda: hospital_lookup.fetch(url)} if url else {}
            rows, counts = update_mapping(payload, rows, args.source_dir, now.date(), **options)
            priority = priority_licenses(rows, state)
            write_mapping(args.mapping, rows)
            _atomic_text(args.priority_file, "".join(number + "\n" for number in priority))
            counts["priority"] = len(priority)
        else:
            bundle = official.build_bundle("licenses", (args.source_dir / "licenses.raw").read_bytes(), allow_small=True)
            report = coverage(rows, payload, state, active_catalog(bundle), now.isoformat())
            markdown = render_markdown(report)
            atomic_json(args.output_json, report)
            _atomic_text(args.output_markdown, markdown)
            counts = {"totals": report["totals"], "gap_total": report["gap_total"]}
        print(json.dumps(counts, ensure_ascii=False))
    except Exception as error:
        # Parser, network and filesystem exceptions may contain private rows or paths.
        print(f"院內對照 {args.command} 失敗（{type(error).__name__}）；未產生可提交的更新。", file=sys.stderr)
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
