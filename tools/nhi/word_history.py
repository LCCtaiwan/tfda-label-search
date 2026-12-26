"""Immutable NHIA Word text snapshots. No item catalog or formulary in comparisons."""
from datetime import date
from difflib import SequenceMatcher
import hashlib
import json
import re

from tools.nhi.build_nhi_lookup import HEADING, MIN_RULES_TEXT_CHARS


def check(ok, message):
    if not ok:
        raise ValueError(message)


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def sections(text):
    # Appendix forms repeat some live chapter numbers (e.g. 9.32.1).
    appendix = re.search(r"(?m)^附表一[ \t　]", text)
    core = text[:appendix.start()] if appendix else text
    starts = [(0, "通則")]
    starts.extend((m.start(), f"第{m[1]}節") for m in re.finditer(r"(?m)^第(\d{1,2})節(?=\D)", core))
    starts.extend((m.start(), m[1]) for m in HEADING.finditer(core))
    starts.sort(key=lambda entry: entry[0])
    if appendix:
        starts.append((appendix.start(), "附表"))
    result = {}
    for i, (start, key) in enumerate(starts):
        end = starts[i + 1][0] if i + 1 < len(starts) else len(text)
        if start == end:
            continue
        check(key not in result, "Word 正文章號重複，請覆核")
        result[key] = text[start:end]
    check("".join(result.values()) == text, "Word 切分未保留原文")
    return result


def differences(before, after):
    def normal(s):
        return re.sub(r"\s+", " ", s).strip()
    changes = []
    for key in dict.fromkeys([*after, *before]):
        if key in before and key in after and normal(before[key]) == normal(after[key]):
            continue
        kind = "新增" if key not in before else "移除" if key not in after else "修改"
        changes.append({"chapter": key, "kind": kind})
    return changes


def highlight(before, after):
    # Line ranges avoid unbounded character matching in long appendices.
    rows = [s.splitlines(keepends=True) for s in (before, after)]
    offsets = []
    for lines in rows:
        positions = [0]
        for line in lines:
            positions.append(positions[-1] + len(line))
        offsets.append(positions)
    result = [[], []]
    for op, a, b, c, d in SequenceMatcher(None, *rows).get_opcodes():
        if op != "equal":
            for i, lo, hi in [(0, a, b), (1, c, d)]:
                if lo < hi:
                    result[i].append([offsets[i][lo], offsets[i][hi]])
    return result


def read_history(root, rules=None, *, publish=None):
    """Recompute the chain before committing or publishing. Never copy arbitrary files."""
    index, folder = root / "word-history.json", root / "versions"
    if not index.exists() and not folder.exists():
        return [], {}
    check(not index.is_symlink() and not folder.is_symlink(), "歷史路徑異常")
    versions = json.loads(index.read_text(encoding="utf-8"))
    check(isinstance(versions, list) and versions, "歷史索引不完整")
    previous, last = {}, ""
    expected = set()
    for v in versions:
        check(set(v) == {"version", "docx_sha256", "text_sha256", "changes"}, "版本欄位異常")
        stamp = v["version"]
        check(date.fromisoformat(stamp).isoformat() == stamp and stamp > last, "版本順序異常")
        check(re.fullmatch(r"[a-f0-9]{64}", v["docx_sha256"]), "Word 指紋異常")
        path = folder / (stamp + ".txt")
        expected.add(path)
        check(path.is_file() and not path.is_symlink(), "歷史條文缺漏")
        text = path.read_bytes().decode()
        check(sha(text) == v["text_sha256"], "歷史條文指紋異常")
        current = sections(text)
        changes = differences(previous, current) if last else []
        check(changes == v["changes"], "歷史差異與原文不一致")
        if publish:
            target = publish / "versions"
            target.mkdir(parents=True, exist_ok=True)
            (target / path.name).write_bytes(text.encode())
            if changes:
                pairs = []
                for c in changes:
                    old, new = previous.get(c["chapter"], ""), current.get(c["chapter"], "")
                    pairs.append({**c, "before": old, "after": new, "highlights": highlight(old, new)})
                (target / (stamp + ".json")).write_text(json.dumps(
                    dict(previous=last, version=stamp, pairs=pairs), ensure_ascii=False), encoding="utf-8")
        previous, last = current, stamp
    check(expected == set(folder.iterdir()), "歷史條文與索引不同步")
    if rules:
        meta = rules["meta"]
        check(last == meta["version_date"] and versions[-1]["docx_sha256"] == meta["docx_sha256"],
              "歷史末版與給付版本不符")
    return versions, previous


def record(root, text, meta, prior, *, review=None):
    versions, previous = read_history(root, prior)
    stamp = meta["version_date"]
    check(date.fromisoformat(stamp).isoformat() == stamp and len(text) >= MIN_RULES_TEXT_CHARS
          and len(text) == meta["text_chars"] and re.fullmatch(r"[a-f0-9]{64}", meta["docx_sha256"]),
          "Word 資料不完整")
    if versions and versions[-1]["version"] == stamp:
        if review is None:
            check(versions[-1]["docx_sha256"] == meta["docx_sha256"]
                  and versions[-1]["text_sha256"] == sha(text), "同版 Word 或內文異動，請人工核對")
            return
        # Only a reviewed transition of the *current* edition is accepted.
        # The Git data-state parent retains the original text and index; the
        # public date-keyed history stays compatible and the new rules retain
        # the reviewed old/new source and text fingerprints.
        old = prior["meta"]
        check(review["version_date"] == stamp
              and review["previous_docx_sha256"] == versions[-1]["docx_sha256"] == old["docx_sha256"]
              and review["previous_pdf_sha256"] == old["pdf_sha256"]
              and review["previous_text_sha256"] == versions[-1]["text_sha256"]
              and review["new_docx_sha256"] == meta["docx_sha256"]
              and review["new_pdf_sha256"] == meta["pdf_sha256"]
              and review["new_text_sha256"] == sha(text)
              and date.fromisoformat(review["reviewed_at"]) >= date.fromisoformat(stamp)
              and date.fromisoformat(review["reviewed_at"]) <= date.today()
              and bool(review["reason"].strip()), "同版修訂核對紀錄不符")
        current = sections(text)
        check(len(current) >= 100 and len(previous.keys() & current.keys()) >= len(previous) * 0.9
              and differences(previous, current) == review["changes"], "同版修訂原文差異超出核對範圍")
        folder = root / "versions"
        path = folder / (stamp + ".txt")
        former = path.read_bytes()
        before = sections((folder / (versions[-2]["version"] + ".txt")).read_bytes().decode()) if len(versions) > 1 else {}
        versions[-1] = dict(version=stamp, docx_sha256=meta["docx_sha256"],
                            text_sha256=sha(text), changes=differences(before, current) if before else [])
        temp_text = root / "word-revision.tmp"
        pending = root / "word-history.tmp"
        try:
            temp_text.write_bytes(text.encode())
            pending.write_text(json.dumps(versions, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            temp_text.replace(path)
            try:
                pending.replace(root / "word-history.json")
            except BaseException:
                path.write_bytes(former)
                raise
        finally:
            temp_text.unlink(missing_ok=True)
            pending.unlink(missing_ok=True)
        return
    check(review is None, "同版修訂必須有已驗證的歷史原文")
    if not versions and prior:
        check(prior["meta"]["docx_sha256"] == meta["docx_sha256"], "請先從原版 Word 建立基準")
    current = sections(text)
    check(len(current) >= 100 and (not versions or stamp > versions[-1]["version"]
          and len(previous.keys() & current.keys()) >= len(previous) * 0.9), "章節異常流失或版本倒退")
    changes = differences(previous, current) if versions else []
    versions.append(dict(version=stamp, docx_sha256=meta["docx_sha256"],
                         text_sha256=sha(text), changes=changes))
    folder = root / "versions"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / (stamp + ".txt")
    with path.open("xb") as handle:
        handle.write(text.encode())
    try:
        pending = root / "word-history.tmp"
        pending.write_text(json.dumps(versions, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        pending.replace(root / "word-history.json")
    except BaseException:
        path.unlink(missing_ok=True)
        raise


def publish_history(root, rules, target):
    versions, _ = read_history(root, rules, publish=target)
    check(not versions or rules is not None, "缺少給付規定")
    (target / "word-history.json").write_text(json.dumps(versions, ensure_ascii=False), encoding="utf-8")
    return len(versions)
