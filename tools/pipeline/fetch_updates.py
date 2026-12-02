#!/usr/bin/env python3
"""Fetch resumable TFDA structured-label updates one calendar day at a time."""

from __future__ import annotations

import argparse
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
import json
from pathlib import Path
import sys
import time
from typing import Callable
from urllib.error import HTTPError, URLError
from zoneinfo import ZoneInfo

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from tools.inserts.tfda_structured import Query, ResponseTooLargeError, TFDAServerError, fetch_xml, parse_xml, retry_delay
from tools.pipeline.fetch_structured import RateLimiter, state_value
from tools.pipeline.static_release import active_catalog, atomic_json, document_order, license_code
from tools.sources import official


class UpdateBatchError(RuntimeError):
    """An update window failed; the last successful cursor remains usable."""

    def __init__(self, message: str, progress: dict | None = None):
        super().__init__(message)
        self.progress = progress


class UnretrievableDayError(RuntimeError):
    """The day cannot be retrieved due to server errors or response size."""

    def __init__(self, error: Exception, attempts: int):
        super().__init__(str(error))
        self.error = error
        self.attempts = attempts


MAX_CONSECUTIVE_FAILED_DAYS = 5
TERMINAL_INITIAL_STATUSES = {"downloaded", "no_document", "unqueryable"}


def closed_through_date() -> date:
    """Use the last fully closed Taiwan calendar day, never a partial current day."""
    return datetime.now(ZoneInfo("Asia/Taipei")).date() - timedelta(days=1)


def initial_state(output_dir: Path, catalog_hash: str, active: dict[str, dict]) -> dict:
    path = output_dir / "state.json"
    if not path.is_file():
        raise UpdateBatchError("初次逐藥證建庫尚未建立 state.json")
    state = json.loads(path.read_text(encoding="utf-8"))
    if state.get("schema_version") != 1 or not isinstance(state.get("items"), dict):
        raise UpdateBatchError("初次逐藥證建庫狀態格式錯誤")
    if state.get("catalog_hash") != catalog_hash:
        raise UpdateBatchError("初次建庫與目前藥證清單版本不同")
    allowed = TERMINAL_INITIAL_STATUSES | ({"pending_per_license"} if state.get("backfill_complete") else set())
    pending = [number for number in active if state["items"].get(number, {}).get("status") not in allowed]
    if pending:
        raise UpdateBatchError(f"初次逐藥證建庫尚有 {len(pending)} 張未完成")
    return state


def validate_unretrievable_days(state: dict) -> list[dict]:
    days = state.get("unretrievable_days", [])
    if not isinstance(days, list):
        raise ValueError("unretrievable_days must be a list")
    consecutive = state.get("consecutive_server_failures", 0)
    if type(consecutive) is not int or consecutive < 0:
        raise ValueError("invalid consecutive failure count")
    seen = set()
    for item in days:
        if not isinstance(item, dict):
            raise ValueError("invalid unretrievable day")
        day = date.fromisoformat(item["date"])
        tried = datetime.fromisoformat(item["last_tried_at"])
        if (day.isoformat() != item["date"] or day < date.fromisoformat(state["start_date"])
            or day > date.fromisoformat(state["closed_through_date"])
            or day >= date.fromisoformat(state["next_date"])
            or item["date"] in seen or not isinstance(item["error"], str) or not item["error"]
            or type(item["attempts"]) is not int or item["attempts"] < 1 or tried.tzinfo is None):
            raise ValueError("invalid unretrievable day")
        seen.add(item["date"])
    return days


def read_backfill_state(path: Path) -> dict | None:
    if not path.is_file():
        return None
    try:
        state = json.loads(path.read_text(encoding="utf-8"))
        start, through, cursor = [date.fromisoformat(state[key]) for key in
                                  ("start_date", "closed_through_date", "next_date")]
        if (state.get("schema_version") != 1 or not isinstance(state.get("complete"), bool)
            or start > through or cursor < start or cursor > through + timedelta(days=1)
            or (state["complete"] and (cursor <= through or not state.get("completed_at") or state.get("last_error")))):
            raise ValueError("inconsistent backfill state")
        validate_unretrievable_days(state)
    except (OSError, KeyError, TypeError, ValueError) as error:
        raise UpdateBatchError("日期回補狀態格式或游標錯誤，停止呼叫 API") from error
    return state


def newest_document(existing_path: Path, incoming: list[dict]) -> dict:
    documents = []
    if existing_path.is_file():
        previous = json.loads(existing_path.read_text(encoding="utf-8"))
        if previous.get("schema_version") != 1 or not isinstance(previous.get("documents"), list):
            raise UpdateBatchError(f"既有結構化仿單格式錯誤：{existing_path.name}")
        documents.extend(previous["documents"])
    documents.extend(incoming)
    by_version = {}
    for document in documents:
        key = (
            str(document.get("license_no") or ""),
            str(document.get("approved_at") or ""),
            str(document.get("version") or ""),
        )
        by_version[key] = document
    return max(
        by_version.values(),
        key=document_order,
    )


def windows(start: date, end: date, maximum: int) -> list[tuple[date, date]]:
    result = []
    cursor = start
    while cursor <= end and len(result) < maximum:
        window_end = cursor
        result.append((cursor, window_end))
        cursor = window_end + timedelta(days=1)
    return result


def fetch_date_xml(query: Query) -> bytes:
    # Date-window retries belong to the coordinator, including its rate limiter.
    return fetch_xml(query, attempts=1)


def is_timeout(error: Exception) -> bool:
    return isinstance(error, TimeoutError) or (
        isinstance(error, URLError) and isinstance(error.reason, TimeoutError)
    )


def fetch_window(query: Query, fetch: Callable[[Query], bytes], limiter: RateLimiter,
                 attempts: int = 3) -> tuple[dict, int, float]:
    for attempt in range(attempts):
        limiter.wait()
        started = time.monotonic()
        response_bytes = 0
        try:
            payload = fetch(query)
            response_bytes = len(payload)
            parsed = parse_xml(payload, query)
        except Exception as error:
            elapsed = round(time.monotonic() - started, 3)
            retryable = (is_timeout(error) or isinstance(error, (ConnectionError, URLError, TFDAServerError)))
            if isinstance(error, HTTPError):
                retryable = error.code == 429 or 500 <= error.code <= 599
            print(json.dumps({"date_window": {
                "start": query.start_date, "end": query.end_date, "attempt": attempt + 1,
                "documents": None, "response_bytes": response_bytes, "elapsed_seconds": elapsed,
                "error": type(error).__name__, "message": str(error)[:500],
            }}, ensure_ascii=False), flush=True)
            if not retryable or attempt == attempts - 1:
                if (is_timeout(error) or isinstance(error, (TFDAServerError, ResponseTooLargeError))
                    or (isinstance(error, HTTPError) and 500 <= error.code <= 599)):
                    raise UnretrievableDayError(error, attempt + 1) from error
                raise
            delay = retry_delay(error, attempt + 1) if isinstance(error, HTTPError) else float(2 ** (attempt + 1))
            time.sleep(max(2.0, delay))
            continue
        elapsed = round(time.monotonic() - started, 3)
        print(json.dumps({"date_window": {
            "start": query.start_date, "end": query.end_date, "attempt": attempt + 1,
            "documents": parsed["document_count"], "response_bytes": response_bytes,
            "elapsed_seconds": elapsed,
        }}, ensure_ascii=False), flush=True)
        return parsed, response_bytes, elapsed


def fetch_updates(
    license_source: Path,
    output_dir: Path,
    *,
    start_date: date | None,
    through_date: date,
    max_windows: int = 1,
    request_delay: float = 2.0,
    fetch: Callable[[Query], bytes] = fetch_date_xml,
    backfill: bool = False,
    skip_to_date: date | None = None,
    retry_failed_days: bool = False,
    limiter: RateLimiter | None = None,
) -> dict:
    if retry_failed_days and (not backfill or skip_to_date):
        raise ValueError("重查失敗日只允許手動回補記錄，不可跳日")
    maximum = 600 if backfill else 8  # 每週排程追補一週＋1 天緩衝
    if not 1 <= max_windows <= maximum:
        raise ValueError(f"每批日期查詢天數必須是 1 到 {maximum}")
    if backfill and max_windows not in (1, 30, 100, 300, 600):
        raise ValueError("日期回補天數必須是 1、30、100、300 或 600")
    if skip_to_date and not backfill:
        raise ValueError("skip_to_date 只允許未完成的日期回補")
    bundle = official.build_bundle("licenses", license_source.read_bytes(), allow_small=True)
    active = active_catalog(bundle)
    output_dir.mkdir(parents=True, exist_ok=True)
    build_state = (state_value(output_dir / "state.json", bundle["content_hash"])
                   if backfill else initial_state(output_dir, bundle["content_hash"], active))
    state_path = output_dir / ("backfill-state.json" if backfill else "updates-state.json")
    if state_path.is_file():
        state = read_backfill_state(state_path) if backfill else json.loads(state_path.read_text(encoding="utf-8"))
        if state.get("schema_version") != 1 or not state.get("next_date"):
            raise UpdateBatchError("日期更新狀態檔格式錯誤")
        cursor = date.fromisoformat(state["next_date"])
        if backfill:
            if start_date and start_date.isoformat() != state.get("start_date"):
                raise UpdateBatchError("回補起始日與既有游標不同；請沿用原起始日或留白續跑")
            through_date = date.fromisoformat(state["closed_through_date"])
            if state.get("complete") is True and not retry_failed_days:
                raise UpdateBatchError("日期回補已完成，請執行既有日期增量")
    elif retry_failed_days:
        raise UpdateBatchError("沒有日期回補狀態可重查")
    elif start_date:
        if backfill and start_date > through_date:
            raise ValueError("回補起始日不可晚於上一個完整日")
        cursor = start_date
        state = {"schema_version": 1, "next_date": cursor.isoformat()}
        if backfill:
            state.update(start_date=cursor.isoformat(), closed_through_date=through_date.isoformat(), complete=False)
    else:
        raise ValueError("第一次日期回補必須提供 backfill_start_date" if backfill else "第一次增量更新必須提供 start_date")
    skip = None
    if skip_to_date:
        if not cursor < skip_to_date <= through_date:
            raise ValueError("backfill_skip_to_date 只能向前且不可超過回補終點")
        skip = {"from_date": cursor.isoformat(), "to_date": skip_to_date.isoformat(),
                "recorded_at": datetime.now(timezone.utc).isoformat()}
        state.setdefault("cursor_skips", []).append(skip)
        state["next_date"] = skip_to_date.isoformat()
        state["consecutive_server_failures"] = 0
        state.pop("last_error", None)
        cursor = skip_to_date
        print(json.dumps({"backfill_cursor_skip": skip}, ensure_ascii=False), flush=True)
    state["catalog_hash"] = bundle["content_hash"]
    atomic_json(state_path, state)
    if not backfill:
        build_state["incremental_initialized"] = True
    atomic_json(output_dir / "state.json", build_state)

    limiter = limiter or RateLimiter(request_delay)
    report = {"windows": 0, "documents": 0, "updated_licenses": 0, "ignored_inactive": 0,
              "response_bytes": 0, "window_results": [], "unretrievable_days": []}
    if skip:
        report["cursor_skip"] = skip
    pending = ([(date.fromisoformat(item["date"]), date.fromisoformat(item["date"]))
                for item in state.get("unretrievable_days", [])] if retry_failed_days
               else windows(cursor, through_date, max_windows))
    while pending:
        window_start, window_end = pending.pop(0)
        query = Query(start_date=window_start.isoformat(), end_date=window_end.isoformat())
        writing = False
        try:
            parsed, response_bytes, elapsed = fetch_window(query, fetch, limiter, attempts=1 if retry_failed_days else 3)
            by_license: dict[str, list[dict]] = defaultdict(list)
            for document in parsed["documents"]:
                number = document["license_no"]
                if number not in active:
                    report["ignored_inactive"] += 1
                    continue
                by_license[number].append(document)
            prepared = []
            for number, documents in by_license.items():
                code = active[number].get("license_code") or license_code(number)
                if not code:
                    continue
                destination = output_dir / "documents" / code[:2] / f"{code}.json"
                latest = newest_document(destination, documents)
                output = dict(parsed)
                output["documents"] = [latest]
                output["document_count"] = 1
                prepared.append((number, code, destination, output, len(documents)))
            # Resolve every document before mutating the checkpoint. If a local
            # write fails, no partial-progress marker may authorize a commit.
            writing = True
            for number, code, destination, output, count in prepared:
                atomic_json(destination, output)
                build_state["items"][number] = {
                    "status": "downloaded",
                    "license_code": code,
                    "checked_at": datetime.now(timezone.utc).isoformat(),
                }
                report["documents"] += count
                report["updated_licenses"] += 1
            atomic_json(output_dir / "state.json", build_state)
            window_result = {
                "start": window_start.isoformat(), "end": window_end.isoformat(),
                "documents": parsed["document_count"], "response_bytes": response_bytes,
                "elapsed_seconds": elapsed,
            }
            if retry_failed_days:
                state["unretrievable_days"] = [item for item in state["unretrievable_days"]
                                               if item["date"] != window_start.isoformat()]
                # A recovered circuit-breaker day resolves its saved server error.
                if (state.get("last_error") or {}).get("window_start") == window_start.isoformat():
                    state.pop("last_error", None)
                failed_dates = {item["date"] for item in state["unretrievable_days"]}
                trailing = date.fromisoformat(state["next_date"]) - timedelta(days=1)
                consecutive = 0
                while trailing.isoformat() in failed_dates:
                    consecutive += 1
                    trailing -= timedelta(days=1)
                state["consecutive_server_failures"] = consecutive
            else:
                state.pop("last_error", None)
                state["consecutive_server_failures"] = 0
                state["next_date"] = (window_end + timedelta(days=1)).isoformat()
                state["last_completed_window"] = {
                    **window_result, "completed_at": datetime.now(timezone.utc).isoformat(),
                }
            atomic_json(state_path, state)
            report["window_results"].append(window_result)
            report["response_bytes"] += response_bytes
            report["windows"] += 1
            # Keep only counters/checkpoints across days, not the previous XML's
            # parsed documents while the next response is downloaded/parsed.
            parsed = by_license = prepared = document = documents = latest = output = None
        except Exception as exc:
            if backfill and not writing and isinstance(exc, UnretrievableDayError):
                failed_day = {
                    "date": window_start.isoformat(),
                    "error": f"{type(exc.error).__name__}: {exc.error}"[:500],
                    "attempts": exc.attempts,
                    "last_tried_at": datetime.now(timezone.utc).isoformat(),
                }
                state["unretrievable_days"] = [item for item in state.get("unretrievable_days", [])
                                               if item["date"] != failed_day["date"]] + [failed_day]
                report["unretrievable_days"].append(failed_day)
                if not retry_failed_days:
                    state["next_date"] = (window_end + timedelta(days=1)).isoformat()
                    state["consecutive_server_failures"] = state.get("consecutive_server_failures", 0) + 1
                if retry_failed_days or state["consecutive_server_failures"] < MAX_CONSECUTIVE_FAILED_DAYS:
                    if not retry_failed_days:
                        state.pop("last_error", None)
                    atomic_json(state_path, state)
                    continue
            if isinstance(exc, UnretrievableDayError):
                exc = exc.error
            if retry_failed_days:
                raise UpdateBatchError(f"{window_start} 重查失敗：{exc}") from exc
            state["last_error"] = {
                "window_start": window_start.isoformat(),
                "window_end": window_end.isoformat(),
                "category": type(exc).__name__,
                "message": str(exc)[:500],
                "failed_at": datetime.now(timezone.utc).isoformat(),
            }
            atomic_json(state_path, state)
            progress = None
            if not writing and (report["windows"] or report["unretrievable_days"] or skip):
                progress = {**report, "next_date": state["next_date"],
                            "failed_window": state["last_error"], "backfill": backfill}
            raise UpdateBatchError(
                f"{window_start} 更新失敗；已完成 {report['windows']} 天，"
                f"續傳游標停在 {state['next_date']}：{exc}", progress=progress,
            ) from exc

    next_date = date.fromisoformat(state["next_date"])
    report["next_date"] = next_date.isoformat()
    report["complete"] = next_date > through_date
    report["remaining_days"] = max(0, (through_date - next_date).days + 1)
    report["unretrievable_day_count"] = len(state.get("unretrievable_days", []))
    if backfill and report["complete"] and not retry_failed_days:
        # Preserve known downloaded labels even if outside this historical range.
        for number, item in active.items():
            if build_state["items"].get(number, {}).get("status") != "downloaded":
                build_state["items"][number] = {
                    "status": "pending_per_license" if state.get("unretrievable_days") else "no_document",
                    "license_code": item["license_code"],
                    "checked_at": datetime.now(timezone.utc).isoformat(),
                }
        updates_path = output_dir / "updates-state.json"
        updates = json.loads(updates_path.read_text()) if updates_path.is_file() else {"schema_version": 1}
        # Never move an existing incremental cursor backwards.
        updates["next_date"] = max(updates.get("next_date", ""), next_date.isoformat())
        updates["catalog_hash"] = bundle["content_hash"]
        updates.pop("last_error", None)
        if state.get("last_completed_window"):
            updates["last_completed_window"] = state["last_completed_window"]
        build_state["incremental_initialized"] = True
        build_state["backfill_complete"] = True
        atomic_json(output_dir / "state.json", build_state)
        atomic_json(updates_path, updates)
        state.pop("last_error", None)
        state["complete"] = True
        state["completed_at"] = datetime.now(timezone.utc).isoformat()
        atomic_json(state_path, state)
    report["pending_per_license_licenses"] = sum(
        build_state["items"].get(number, {}).get("status") == "pending_per_license" for number in active
    )
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--license-source", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--start-date", type=date.fromisoformat)
    parser.add_argument("--through-date", type=date.fromisoformat)
    parser.add_argument("--max-windows", type=int, default=1)
    parser.add_argument("--request-delay", type=float, default=2.0)
    args = parser.parse_args()
    report = fetch_updates(
        args.license_source,
        args.output_dir,
        start_date=args.start_date,
        through_date=args.through_date or closed_through_date(),
        max_windows=args.max_windows,
        request_delay=args.request_delay,
    )
    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()
