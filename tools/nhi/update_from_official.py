#!/usr/bin/env python3
"""Download and validate NHI rules only; atomic JSON, no TFDA calls or HTML.

Ported from LCCtaiwan/chemodrugstable-query@3d4f4e3; see docs/nhi-port.md.
"""
from __future__ import annotations
import argparse
import hashlib
import html
import http.client
import json
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
import zlib
from typing import Callable
from datetime import date, datetime, timezone
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from tools.sources.official import ALLOWED_HOSTS

USER_AGENT = "TFDA-label-search-NHI/1.0"
MIN_RULES_PDF_BYTES = 2_000_000
MIN_RULES_PDF_PAGES = 300
MIN_RULES_DOCX_BYTES = 2_000_000


class OfficialRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        checked_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class TransientDownloadError(RuntimeError):
    """官方來源暫時無法下載；可安全跳過本次發布。"""


class DownloadIntegrityError(RuntimeError):
    """下載內容不完整；重試同一官方來源，不放寬資料驗證。"""


class LinkParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.links: list[tuple[str, str]] = []
        self._href = ""
        self._text: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() != "a":
            return
        values = dict(attrs)
        self._href = values.get("href") or ""
        self._text = []

    def handle_data(self, data: str) -> None:
        if self._href:
            self._text.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "a" and self._href:
            self.links.append((self._href, " ".join(self._text).strip()))
            self._href = ""
            self._text = []


def checked_url(value: str) -> str:
    parsed = urllib.parse.urlparse(value)
    if (parsed.scheme != "https" or (parsed.hostname or "").lower() not in ALLOWED_HOSTS
            or parsed.username or parsed.password or parsed.port not in (None, 443)):
        raise RuntimeError(f"不允許的下載網址：{value}")
    return value


def is_transient_download_error(exc: BaseException) -> bool:
    if isinstance(exc, urllib.error.HTTPError):
        return exc.code in {408, 425, 429} or 500 <= exc.code < 600
    return True


def download(
    url: str,
    target: Path,
    timeout: int = 240,
    attempts: int = 5,
    *,
    validator: Callable[[Path], object] | None = None,
) -> tuple[str, str]:
    checked = checked_url(url)
    if attempts < 1:
        raise ValueError("attempts must be at least 1")
    for attempt in range(1, attempts + 1):
        request = urllib.request.Request(
            checked, headers={"User-Agent": USER_AGENT, "Accept-Encoding": "identity"}
        )
        partial: Path | None = None
        received = 0
        try:
            # Publish only complete, validated bytes; never overwrite a usable target
            # with a failed attempt. Keep the temporary file on the same filesystem.
            with tempfile.NamedTemporaryFile(dir=target.parent, suffix=".part", delete=False) as handle:
                partial = Path(handle.name)
                with urllib.request.build_opener(OfficialRedirect()).open(request, timeout=timeout) as response:
                    final_url = checked_url(response.geturl())
                    content_disposition = response.headers.get("Content-Disposition", "")
                    length = response.headers.get("Content-Length")
                    if length is not None and not re.fullmatch(r"[0-9]+", length.strip()):
                        raise DownloadIntegrityError("Content-Length 格式不正確")
                    while chunk := response.read(1024 * 1024):
                        handle.write(chunk)
                        received += len(chunk)
                        if received > 64 * 1024 * 1024:
                            raise RuntimeError("健保下載超過 64 MiB，停止更新")
            if not received:
                raise DownloadIntegrityError("下載結果為空")
            if length is not None and received != int(length):
                raise DownloadIntegrityError(
                    f"下載長度不符：預期 {length} bytes，收到 {received} bytes"
                )
            if validator is not None:
                validator(partial)
            partial.replace(target)
            return final_url, content_disposition
        except (
            urllib.error.URLError, TimeoutError, ConnectionError, http.client.HTTPException,
            DownloadIntegrityError, zipfile.BadZipFile, EOFError, zlib.error,
            UnicodeDecodeError, json.JSONDecodeError,
        ) as exc:
            if not is_transient_download_error(exc):
                raise
            detail = f"{type(exc).__name__}: {exc}; bytes={received}"
            if partial is not None and partial.exists():
                detail += f"; sha256={hashlib.sha256(partial.read_bytes()).hexdigest()}"
            if attempt == attempts:
                raise TransientDownloadError(
                    f"官方來源下載或完整性檢查失敗（共嘗試 {attempts} 次）：{checked}；{detail}"
                ) from exc
            delay = min(5 * (2 ** (attempt - 1)), 60)
            print(f"下載中斷，第 {attempt}/{attempts} 次；{delay} 秒後重試：{detail}", file=sys.stderr)
            time.sleep(delay)
        finally:
            if partial is not None:
                partial.unlink(missing_ok=True)
    raise RuntimeError(f"下載失敗：{checked}")


def version_key(value: str) -> tuple[int, int, int]:
    match = re.fullmatch(r"\s*(\d{3})[.\-/](\d{1,2})[.\-/](\d{1,2})\s*", value)
    if not match:
        raise RuntimeError(f"無法辨識民國日期版本：{value}")
    values = tuple(int(part) for part in match.groups())
    date(values[0] + 1911, values[1], values[2])
    return values


def detect_docx_modified_version(docx_path: Path) -> str:
    try:
        with zipfile.ZipFile(docx_path) as archive:
            core = archive.read("docProps/core.xml").decode("utf-8", "replace")
    except (OSError, KeyError, zipfile.BadZipFile) as exc:
        raise RuntimeError("官方 Word 檔結構異常，無法辨識最新版日期") from exc
    match = re.search(
        r"<dcterms:modified[^>]*>(\d{4})-(\d{2})-(\d{2})T", core
    )
    if not match:
        raise RuntimeError("官方 Word 檔缺少修改日期，無法辨識最新版日期")
    year, month, day = (int(part) for part in match.groups())
    if year <= 1911:
        raise RuntimeError(f"官方 Word 檔修改年份異常：{year}")
    return f"{year - 1911}.{month}.{day}"


def normalize_version_match(match: tuple[str, str, str]) -> str:
    year, month, day = match
    return f"{int(year)}.{int(month)}.{int(day)}"


def detect_rules_version(pdf_path: Path, source_name: str = "") -> str:
    try:
        result = subprocess.run(
            ["pdftotext", "-f", "1", "-l", "60", "-layout", str(pdf_path), "-"],
            check=True,
            capture_output=True,
            timeout=120,
        )
    except FileNotFoundError as exc:
        raise RuntimeError("找不到 pdftotext；GitHub Actions 需安裝 poppler-utils") from exc
    except subprocess.CalledProcessError as exc:
        raise RuntimeError("PDF 無法轉成文字") from exc
    text = result.stdout.decode("utf-8", "replace")
    versions = re.findall(
        r"[\(（]\s*(\d{3})\s*[.\uff0e]\s*(\d{1,2})\s*[.\uff0e]\s*(\d{1,2})\s*更新\s*[\)）]",
        text,
    )
    if versions:
        return normalize_version_match(versions[0])
    decoded_name = urllib.parse.unquote(source_name)
    compact = re.search(r"(?<!\d)(\d{3})(\d{2})(\d{2})(?!\d)", decoded_name)
    if compact:
        return normalize_version_match(compact.groups())
    versions = re.findall(
        r"(?<!\d)(\d{3})\s*[.\uff0e]\s*(\d{1,2})\s*[.\uff0e]\s*(\d{1,2})(?:\s*更新)?",
        text,
    )
    if versions:
        return normalize_version_match(versions[0])
    raise RuntimeError("無法從給付規定 PDF 前 60 頁或官方下載檔名辨識版本日期")


def detect_pdf_metadata_version(info_text: str) -> str:
    metadata_versions: list[tuple[int, int, int]] = []
    months = {
        name: index for index, name in enumerate(
            ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"),
            start=1,
        )
    }
    for month, day, year in re.findall(
        r"^(?:CreationDate|ModDate):\s+\w{3}\s+([A-Z][a-z]{2})\s+(\d{1,2})\s+.*\s+(\d{4})(?:\s|$)",
        info_text,
        re.MULTILINE,
    ):
        if month in months and int(year) > 1911:
            metadata_versions.append((int(year) - 1911, months[month], int(day)))
    if not metadata_versions:
        return ""
    year, month, day = max(metadata_versions)
    return f"{year}.{month}.{day}"


def inspect_rules_pdf(pdf_path: Path) -> dict[str, object]:
    size = pdf_path.stat().st_size
    if size < MIN_RULES_PDF_BYTES:
        raise RuntimeError(f"給付規定 PDF 過小：{size:,} bytes")
    if pdf_path.read_bytes()[:5] != b"%PDF-":
        raise RuntimeError("給付規定下載結果不是 PDF 檔")
    try:
        result = subprocess.run(
            ["pdfinfo", str(pdf_path)], check=True, capture_output=True, text=True, timeout=60
        )
    except FileNotFoundError as exc:
        raise RuntimeError("找不到 pdfinfo；GitHub Actions 需安裝 poppler-utils") from exc
    except subprocess.CalledProcessError as exc:
        raise RuntimeError("給付規定 PDF 結構檢查失敗") from exc
    page_match = re.search(r"^Pages:\s*(\d+)\s*$", result.stdout, re.MULTILINE)
    if not page_match:
        raise RuntimeError("無法辨識給付規定 PDF 頁數")
    pages = int(page_match.group(1))
    if pages < MIN_RULES_PDF_PAGES:
        raise RuntimeError(f"給付規定 PDF 頁數異常：{pages} 頁")
    metadata_version = detect_pdf_metadata_version(result.stdout)
    return {
        "bytes": size,
        "pages": pages,
        "sha256": hashlib.sha256(pdf_path.read_bytes()).hexdigest(),
        "metadataVersion": metadata_version,
    }


def inspect_rules_docx(docx_path: Path) -> dict[str, object]:
    size = docx_path.stat().st_size
    if size < MIN_RULES_DOCX_BYTES:
        raise RuntimeError(f"給付規定 Word 過小：{size:,} bytes")
    version = detect_docx_modified_version(docx_path)
    try:
        with zipfile.ZipFile(docx_path) as archive:
            if any(info.file_size > 64 * 1024 * 1024 for info in archive.infolist()):
                raise RuntimeError("給付規定 Word 解壓檔案過大")
            if archive.testzip() is not None:
                raise RuntimeError("給付規定 Word ZIP 完整性檢查失敗")
            if "word/document.xml" not in archive.namelist():
                raise RuntimeError("給付規定 Word 缺少 document.xml")
    except zipfile.BadZipFile as exc:
        raise RuntimeError("給付規定 Word 不是有效 DOCX") from exc
    return {
        "bytes": size,
        "sha256": hashlib.sha256(docx_path.read_bytes()).hexdigest(),
        "modifiedVersion": version,
    }


def assess_source_versions(official_version: str, pdf_file_version: str, previous_version: str) -> str:
    official_key = version_key(official_version)
    previous_key = version_key(previous_version)
    if official_key < previous_key:
        raise RuntimeError(
            f"官方 Word 版本倒退：Word {official_version}，線上既有版本 {previous_version}"
        )
    if pdf_file_version and version_key(pdf_file_version) > official_key:
        raise RuntimeError(
            f"PDF 檔案日期 {pdf_file_version} 新於官方 Word {official_version}，停止自動發布"
        )
    return "ready"


def write_status(path: Path | None, status: str, message: str, **details: object) -> None:
    if not path:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps({"status": status, "message": message, **details}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def find_whole_rules_file(page_html: str, page_url: str, suffix: str) -> str:
    parser = LinkParser()
    parser.feed(page_html)
    candidates = []
    for href, label in parser.links:
        url = urllib.parse.urljoin(page_url, html.unescape(href))
        if "整份" not in re.sub(r"\s+", "", label) or not urllib.parse.urlsplit(url).path.lower().endswith(suffix):
            continue
        candidates.append(checked_url(url))
    candidates = list(dict.fromkeys(candidates))
    if len(candidates) != 1:
        raise RuntimeError(f"無法唯一辨識健保署整份給付規定 {suffix}：{len(candidates)} 個；請人工核對官網")
    return candidates[0]


def update_rules(output: Path, source: dict, *, fetch=download, expected_chapters: set[str] | None = None) -> dict:
    from tools.nhi.build_nhi_lookup import extract_docx_text, extract_chapters, read_rules, validate_rules, HEADING
    # Validate prior state before downloading; corruption must never reset history.
    previous = read_rules(output) if output.exists() else None
    with tempfile.TemporaryDirectory(prefix="nhi-rules-") as directory:
        temp = Path(directory)
        page = temp / "page.html"
        fetch(source["rulesPage"], page)
        page_html = page.read_text(encoding="utf-8")
        docx_url = find_whole_rules_file(page_html, source["rulesPage"], ".docx")
        pdf_url = find_whole_rules_file(page_html, source["rulesPage"], ".pdf")
        docx = temp / "rules.docx"
        pdf = temp / "rules.pdf"
        final_docx, _ = fetch(docx_url, docx, validator=inspect_rules_docx)
        final_pdf, filename = fetch(pdf_url, pdf, validator=inspect_rules_pdf)
        word_facts = inspect_rules_docx(docx)
        pdf_facts = inspect_rules_pdf(pdf)
        version = str(word_facts["modifiedVersion"])
        printed_version = detect_rules_version(pdf, filename)
        version_key(printed_version)
        assess_source_versions(version, printed_version, previous["meta"]["version"] if previous else version)
        assess_source_versions(version, str(pdf_facts["metadataVersion"]), version)
        if date(version_key(version)[0] + 1911, *version_key(version)[1:]) > datetime.now(timezone.utc).date():
            raise RuntimeError("健保 Word 版本日期晚於今天")
        if previous and version_key(version) == version_key(previous["meta"]["version"]):
            for field, digest in (("docx_sha256", word_facts["sha256"]), ("pdf_sha256", pdf_facts["sha256"])):
                if previous["meta"][field] != digest:
                    raise RuntimeError(f"健保規定同版內容雜湊改變：{field}，請人工核對")
        text = extract_docx_text(docx)
        expected = {match[1] for match in HEADING.finditer(text)}
        chapters, missing = extract_chapters(text, expected)
        if missing or len(chapters) < 100:
            raise RuntimeError(f"健保條文章節不完整：{len(chapters)} 章；缺漏或重複：{missing[:20]}")
        if previous and (len(chapters) < len(previous["chapters"]) * 0.9
                         or len(text) < previous["meta"]["text_chars"] * 0.9):
            raise RuntimeError("健保條文較上一版減少超過 10%，請人工核對")
        if expected_chapters:
            absent = sorted(expected_chapters - chapters.keys())
            if absent:
                raise RuntimeError(f"健保品項所列給付章節在 Word 找不到：{absent[:20]}")
        meta = {
            "version": version,
            "version_date": date(version_key(version)[0] + 1911, *version_key(version)[1:]).isoformat(),
            "retrieved_at": datetime.now(timezone.utc).isoformat(),
            "official_url": checked_url(source["rulesPage"]),
            "docx_url": checked_url(final_docx), "pdf_url": checked_url(final_pdf),
            "docx_sha256": word_facts["sha256"], "pdf_sha256": pdf_facts["sha256"],
            "docx_bytes": word_facts.get("bytes"), "pdf_bytes": pdf_facts.get("bytes"),
            "pdf_pages": pdf_facts.get("pages"),
            "pdf_printed_version": printed_version, "pdf_metadata_version": pdf_facts["metadataVersion"],
            "chapter_count": len(chapters), "text_chars": len(text),
        }
        payload = validate_rules({"schema_version": 1, "meta": meta, "chapters": chapters})
        output.parent.mkdir(parents=True, exist_ok=True)
        # A single file is the data-state transaction. Failed writes leave the old file intact.
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=output.parent, suffix=".tmp", delete=False) as handle:
            pending = Path(handle.name)
            try:
                json.dump(payload, handle, ensure_ascii=False, separators=(",", ":"))
                handle.write("\n")
            except BaseException:
                pending.unlink(missing_ok=True)
                raise
        try:
            pending.replace(output)
        finally:
            pending.unlink(missing_ok=True)
        return meta


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--source", type=Path, default=Path(__file__).with_name("rules_source.json"))
    parser.add_argument("--items", type=Path, required=True, help="已驗證的 nhi_items.raw，沿用既有下載")
    parser.add_argument("--status-file", type=Path, required=True)
    args = parser.parse_args()
    try:
        from tools.sources.official import build_bundle
        from tools.nhi.build_nhi_lookup import chapter_tokens
        items = build_bundle("nhi_items", args.items.read_bytes())["records"]
        expected = {number for item in items for number in chapter_tokens(item.get("benefit_chapter", ""))}
        meta = update_rules(args.output, json.loads(args.source.read_text(encoding="utf-8")), expected_chapters=expected)
        write_status(args.status_file, "ready", "健保規定驗證完成", **meta)
    except Exception as error:
        write_status(args.status_file, "failed", str(error))
        print(f"健保規定更新失敗；保留上一個已驗證版本：{error}", file=sys.stderr)
        raise SystemExit(1) from error
    print(json.dumps(meta, ensure_ascii=False))


if __name__ == "__main__":
    main()
