#!/usr/bin/env python3
"""NHI Word plain text and chapter extraction; no HTML or TFDA downloads.

Adapted from LCCtaiwan/chemodrugstable-query@3d4f4e3 (same author;
port explicitly authorized by the owner). See docs/nhi-port.md.
"""
from __future__ import annotations

import json
import re
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

MIN_RULES_TEXT_CHARS = 500_000
OFFICIAL_RULES_PAGE = "https://www.nhi.gov.tw/ch/np-2508-1.html"


def chapter_tokens(value: str) -> list[str]:
    if not value.strip():
        return []
    tokens = []
    for raw in re.split(r"[,;，；、]", value):
        token = re.sub(r"\s+", "", raw).rstrip(".")
        if not re.fullmatch(r"\d{1,2}(?:\.\d{1,3}){1,5}", token):
            raise ValueError(f"無法辨識健保給付章節：{value}")
        if token not in tokens:
            tokens.append(token)
    return tokens


def extract_docx_text(docx_path: Path, minimum_chars: int = MIN_RULES_TEXT_CHARS) -> str:
    try:
        with zipfile.ZipFile(docx_path) as archive:
            document = archive.read("word/document.xml")
    except (OSError, KeyError, zipfile.BadZipFile) as exc:
        raise RuntimeError("健保署 Word 檔結構異常，無法讀取條文") from exc
    try:
        root = ET.fromstring(document)
    except ET.ParseError as exc:
        raise RuntimeError("健保署 Word 內文 XML 損壞") from exc
    word_ns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    lines: list[str] = []
    for paragraph in root.iter(f"{word_ns}p"):
        parts: list[str] = []
        for node in paragraph.iter():
            if node.tag == f"{word_ns}t":
                parts.append(node.text or "")
            elif node.tag == f"{word_ns}tab":
                parts.append("\t")
            elif node.tag in {f"{word_ns}br", f"{word_ns}cr"}:
                parts.append("\n")
        value = "".join(parts)
        if value.strip():
            lines.append(value)
    text = "\n".join(lines)
    if len(text) < minimum_chars:
        raise RuntimeError(f"健保署 Word 條文文字過少：{len(text):,} 字元")
    return text


# A chapter heading must occupy the start of a line. The complete number is
# captured before title text, so 9.2 cannot match 9.20 or 9.2.1.
HEADING = re.compile(r"(?m)^[ \t]*(\d{1,2}(?:\.\d{1,3}){1,5})(?:[ \t]*\.)?[ \t]*(?=[^\d\s.])")


def extract_chapters(text: str, expected: set[str]) -> tuple[dict, list[str]]:
    # Keep Word's extracted text verbatim, including punctuation and line breaks.
    headings = list(HEADING.finditer(text))
    by_number = {}
    for heading in headings:
        by_number.setdefault(heading[1], []).append(heading)
    chapters = {}
    missing = []
    for number in sorted(expected, key=lambda key: tuple(map(int, key.split(".")))):
        chapter_tokens(number)
        matches = by_number.get(number, [])
        # Repeated headings can be a contents page. Fail rather than select one.
        if len(matches) != 1:
            missing.append(number)
            continue
        start = matches[0]
        end = len(text)
        for heading in headings:
            if heading.start() > start.start() and not heading[1].startswith(number + "."):
                end = heading.start()
                break
        content = text[start.start():end].rstrip("\n")
        if not content[start.end() - start.start():].strip():
            missing.append(number)
            continue
        chapters[number] = {"title": content.splitlines()[0], "text": content}
    return chapters, missing


def validate_rules(payload: dict) -> dict:
    from tools.nhi.update_from_official import version_key, checked_url
    if payload.get("schema_version") != 1 or not payload.get("chapters"):
        raise ValueError("健保規定不是已驗證的非空章節資料")
    meta = payload["meta"]
    version_key(meta["version"])
    from datetime import date, datetime
    if date.fromisoformat(meta["version_date"]) != date(version_key(meta["version"])[0] + 1911, *version_key(meta["version"])[1:]):
        raise ValueError("健保規定版本日期不一致")
    if not datetime.fromisoformat(meta["retrieved_at"]).tzinfo:
        raise ValueError("健保規定擷取日期缺少時區")
    for field in ("official_url", "docx_url", "pdf_url"):
        checked_url(meta[field])
    for field in ("docx_sha256", "pdf_sha256"):
        if not re.fullmatch(r"[a-f0-9]{64}", meta[field]):
            raise ValueError("健保規定來源雜湊錯誤")
    for number, chapter in payload["chapters"].items():
        if chapter_tokens(number) != [number] or not isinstance(chapter.get("text"), str):
            raise ValueError("健保規定章節格式錯誤")
        heading = HEADING.match(chapter["text"])
        if not heading or heading[1] != number or not chapter["text"][heading.end():].strip():
            raise ValueError(f"健保規定章節原文錯誤：{number}")
    return payload


def read_rules(path: Path) -> dict:
    return validate_rules(json.loads(path.read_text(encoding="utf-8")))
