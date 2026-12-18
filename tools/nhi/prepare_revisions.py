"""Prepare a review candidate from public NHIA notices and local two-column PDFs.

Manual, offline tool. Requires pdfplumber only on the reviewer's machine.
Print JSON to stdout for review. Never writes into the published site.
"""
import argparse
from datetime import date
from difflib import SequenceMatcher
import hashlib
import json
from pathlib import Path
import re


def require(ok, message):
    if not ok:
        raise ValueError(message)


def paragraphs(lines):
    # Keep every non-whitespace character. Treat numbered clauses as line starts.
    raw = "\n".join(lines)
    text = re.sub(r"(?<=[一-鿿]) +(?=[一-鿿])| +(?=[、；，。])", "", raw)
    text = re.sub(r"\n(?!\d+\.(?!\d)|[（(]\d+[）)]|I{1,3}\.|[Ⅰ-Ⅻ])", " ", text)
    text = re.sub(r"(?<=[一-鿿]) +(?=[一-鿿])|(?<=[、，。；：]) +", "", text)
    require("".join(text.split()) == "".join(raw.split()), "文字比對失敗")
    require(not re.search(r"\(cid:|\ufffd|[\ue000-\uf8ff]", text), "無法辨識字型")
    return text


def compare(before, after):
    # Changes are navigation aids only, never a clinical interpretation.
    pairs = SequenceMatcher(None, before, after, autojunk=False)
    spans = [[], []]
    for op, a, b, c, d in pairs.get_opcodes():
        if op != "equal":
            for i, start, end, text in [(0, a, b, before), (1, c, d, after)]:
                if text[start:end].strip():
                    spans[i].append([start, end])
    return dict(before=before, after=after, highlights=spans)


def parse_notice(item, folder):
    import pdfplumber
    require(set(item) == set("number topic posted issued chapters url pdf sha256".split()), "公告欄位不符")
    number = re.fullmatch(r"健保審字第(\d{10})號", item["number"])
    require(number and re.fullmatch(r"https://www\.nhi\.gov\.tw/ch/cp-[\w-]+\.html", item["url"])
            and re.fullmatch(r"https://www\.nhi\.gov\.tw/ch/dl-[\w-]+\.pdf", item["pdf"]), "來源不符")
    for field in ("posted", "issued"):
        date.fromisoformat(item[field])
    path = folder / (number[1] + ".pdf")
    require(hashlib.sha256(path.read_bytes()).hexdigest() == item["sha256"], "附件已變更")
    rows = {}
    current = None
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            tables = page.find_tables()
            require(len(tables) == 1, "需人工檢查跨表格式")
            table = tables[0]
            if page.page_number == 1:
                title = page.crop((0, 0, page.width, table.bbox[1])).extract_text()
                dates = re.findall(r"自(\d{3})[年年](\d+)月(\d+)日生效", "".join(title.split()))
                require(len(dates) == 1, "無法確認生效日")
                y, m, d = map(int, dates[0])
                effective = date(y + 1911, m, d).isoformat()
            cells = table.extract(x_tolerance=1.7, y_tolerance=4)
            if cells[0] == ["修訂後給付規定", "原給付規定"]:
                cells = cells[1:]
            else:
                require(page.page_number > 1 and "給付規定" not in cells[0][0][:12], "欄序待核對")
            for after, before in cells:
                chapter = re.match(r"^(\d+(?:\.\d+)+)\.", after)
                if chapter:
                    current = chapter[1]
                    require(before.startswith(current + ".") and current not in rows, "章號不一致")
                    rows[current] = (page.page_number, [], [])
                require(current and before and after, "比較欄缺漏")
                rows[current][1].append(before)
                rows[current][2].append(after)
        require(set(rows) == set(item["chapters"]), "章節未完整擷取")
    changes = [dict(chapter=ch, page=p, **compare(paragraphs(old), paragraphs(new)))
               for ch, (p, old, new) in rows.items()]
    return {**item, "effective": effective, "changes": changes}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("index", type=Path)
    parser.add_argument("attachments", type=Path)
    parser.add_argument("--reviewed", required=True, type=date.fromisoformat)
    args = parser.parse_args()
    notices = [parse_notice(item, args.attachments) for item in json.loads(args.index.read_text())]
    require(notices and len({n["number"] for n in notices}) == len(notices), "公告空白或重複")
    require(all(date.fromisoformat(n["posted"]) <= args.reviewed for n in notices), "核對日早於公告日")
    print(json.dumps(dict(reviewed=args.reviewed.isoformat(), notices=notices), ensure_ascii=False, indent=2))
