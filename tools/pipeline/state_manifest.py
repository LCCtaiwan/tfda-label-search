#!/usr/bin/env python3
"""Validate a data-state checkout and write a small auditable manifest."""

from __future__ import annotations

import argparse
from collections import Counter
from datetime import date, datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from tools.pipeline.static_release import (
    StaticReleaseError,
    active_catalog,
    atomic_json,
    official_snapshot_age_days,
    load_documents,
    validated_source_snapshot,
)
from tools.pipeline.fetch_updates import closed_through_date, validate_unretrievable_days
TERMINAL_STATUSES = {"downloaded", "no_document", "unqueryable"}
MAX_GIT_FILE_BYTES = 95 * 1024 * 1024


def tree_hash(paths: list[Path], root: Path) -> str:
    digest = hashlib.sha256()
    for path in sorted(paths):
        digest.update(path.relative_to(root).as_posix().encode("utf-8"))
        digest.update(path.read_bytes())
    return digest.hexdigest()


def validate_git_payload(paths: list[Path], root: Path, max_bytes: int = MAX_GIT_FILE_BYTES) -> dict:
    if max_bytes < 1:
        raise ValueError("Git 單檔上限必須大於零")
    largest = max(paths, key=lambda path: path.stat().st_size, default=None)
    largest_size = largest.stat().st_size if largest else 0
    if largest_size > max_bytes:
        raise StaticReleaseError(
            f"data-state 單檔超過 {max_bytes} bytes：{largest.relative_to(root)}"
        )
    return {
        "file_count": len(paths),
        "total_bytes": sum(path.stat().st_size for path in paths),
        "largest_file": largest.relative_to(root).as_posix() if largest else "",
        "largest_file_bytes": largest_size,
        "git_file_limit_bytes": max_bytes,
    }


def summarize_state(state: dict, active: dict[str, dict], document_files: list[Path]) -> dict:
    if state.get("schema_version") != 1 or not isinstance(state.get("items"), dict):
        raise StaticReleaseError("結構化仿單續傳狀態格式錯誤")
    items = state["items"]
    retired = set(items) - set(active)
    statuses = Counter(str(item.get("status") or "missing") for item in items.values())
    terminal = sum(1 for number in active if items.get(number, {}).get("status") in TERMINAL_STATUSES)
    downloaded = sum(1 for number in active if items.get(number, {}).get("status") == "downloaded")
    if len(document_files) < downloaded:
        raise StaticReleaseError("標示已下載的仿單數量大於實際文件數")
    pending = len(active) - terminal
    return {
        "active_licenses": len(active),
        "checked_licenses": terminal,
        "downloaded_licenses": downloaded,
        "pending_licenses": pending,
        "pending_per_license_licenses": sum(
            items.get(number, {}).get("status") == "pending_per_license" for number in active
        ),
        "document_files": len(document_files),
        "retired_state_items": len(retired),
        "checked_coverage": terminal / len(active),
        "structured_coverage": downloaded / len(active),
        "complete": pending == 0,
        "statuses": dict(sorted(statuses.items())),
    }


def validate_downloaded_documents(
    structured_dir: Path,
    state: dict,
    active: dict[str, dict],
) -> None:
    """Prove every item marked downloaded has its own matching JSON file."""
    expected: dict[Path, str] = {}
    for number, item in state.get("items", {}).items():
        if item.get("status") != "downloaded":
            continue
        code = str(item.get("license_code") or "")
        catalog_code = str(active.get(number, {}).get("license_code") or "")
        if number in active and (not catalog_code or code != catalog_code):
            raise StaticReleaseError(f"{number} 的已下載狀態缺少正確藥證代碼")
        path = structured_dir / "documents" / code[:2] / f"{code}.json"
        if not code or path in expected:
            raise StaticReleaseError(f"{number} 的已下載狀態缺少唯一藥證代碼")
        expected[path] = number

    for path, number in expected.items():
        if not path.is_file():
            raise StaticReleaseError(f"{number} 標示已下載，但找不到對應仿單檔")
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            raise StaticReleaseError(f"{number} 的仿單檔無法讀取") from error
        documents = payload.get("documents")
        if (
            payload.get("schema_version") != 1
            or not isinstance(documents, list)
            or payload.get("document_count") != len(documents)
            or not documents
            or any(str(document.get("license_no") or "").strip() != number for document in documents)
        ):
            raise StaticReleaseError(f"{number} 的仿單檔內容與續傳狀態不符")

    actual = set((structured_dir / "documents").rglob("*.json"))
    unexpected = sorted(actual - set(expected))
    if unexpected:
        relative = unexpected[0].relative_to(structured_dir).as_posix()
        raise StaticReleaseError(f"結構化仿單檔沒有對應的 downloaded 狀態：{relative}")


def summarize_incremental(path: Path, catalog_hash: str, checkpoint_error: dict | None = None) -> dict:
    if not path.is_file():
        return {
            "incremental_initialized": False,
            "incremental_next_date": "",
            "incremental_lag_days": None,
            "incremental_last_completed_end": "",
        }
    state = json.loads(path.read_text(encoding="utf-8"))
    if state.get("schema_version") != 1 or not state.get("next_date"):
        raise StaticReleaseError("結構化仿單增量狀態格式錯誤")
    if state.get("catalog_hash") != catalog_hash:
        raise StaticReleaseError("增量狀態使用的藥證清單不是目前版本")
    if state.get("last_error") and state["last_error"] != checkpoint_error:
        raise StaticReleaseError("增量狀態仍留有未解決錯誤")
    try:
        next_date = datetime.fromisoformat(str(state["next_date"])).date()
    except ValueError as error:
        raise StaticReleaseError("增量狀態 next_date 格式錯誤") from error
    lag_days = max(0, (closed_through_date() - next_date).days + 1)
    last_completed = state.get("last_completed_window") or {}
    return {
        "incremental_initialized": True,
        "incremental_next_date": next_date.isoformat(),
        "incremental_lag_days": lag_days,
        "incremental_last_completed_end": str(last_completed.get("end") or ""),
    }


def summarize_backfill(path: Path, build_state: dict, checkpoint_error: dict | None = None) -> dict:
    if not path.is_file():
        if build_state.get("backfill_complete"):
            raise StaticReleaseError("已完成的日期回補游標遺失")
        return {"backfill_initialized": False, "backfill_complete": False, "unretrievable_day_count": 0}
    state = json.loads(path.read_text(encoding="utf-8"))
    try:
        start = datetime.strptime(state["start_date"], "%Y-%m-%d").date()
        through = datetime.strptime(state["closed_through_date"], "%Y-%m-%d").date()
        cursor = datetime.strptime(state["next_date"], "%Y-%m-%d").date()
        failed_days = validate_unretrievable_days(state)
    except (KeyError, TypeError, ValueError) as error:
        raise StaticReleaseError("日期回補狀態日期錯誤") from error
    complete = state.get("complete")
    if (state.get("schema_version") != 1 or not isinstance(complete, bool)
        or start > through or cursor < start or cursor > through + timedelta(days=1)
        or (complete != (cursor > through) and not (checkpoint_error and not complete))
        or (complete and not state.get("completed_at"))
        or (state.get("last_error") and state["last_error"] != checkpoint_error)):
        raise StaticReleaseError("日期回補狀態不一致或仍有未解決錯誤")
    if bool(build_state.get("backfill_complete")) != complete:
        raise StaticReleaseError("日期回補與建庫完成狀態不一致")
    return {"backfill_initialized": True, "backfill_complete": complete,
            "backfill_start_date": start.isoformat(), "backfill_next_date": cursor.isoformat(),
            "backfill_closed_through_date": through.isoformat(),
            "unretrievable_day_count": len(failed_days)}


def validate_checkpoint_report(path: Path, structured_dir: Path) -> tuple[bool, dict]:
    """Accept only a failed request after a contiguous, fully saved checkpoint.

    This permits saving progress, never publishing it. Default release validation
    continues to reject last_error. All source/document/hash/size checks still run.
    """
    try:
        report = json.loads(path.read_text(encoding="utf-8"))
        progress = report["progress"]
        backfill = progress["backfill"]
        if report.get("partial_progress") is not True or not isinstance(backfill, bool):
            raise ValueError("missing marker")
        state = json.loads((structured_dir / ("backfill-state.json" if backfill else "updates-state.json")).read_text())
        error = progress["failed_window"]
        cursor = date.fromisoformat(state["next_date"])
        failed_end = date.fromisoformat(error["window_end"])
        failed_start = date.fromisoformat(error["window_start"])
        recorded = progress.get("unretrievable_days", [])
        if (state.get("last_error") != error or progress["next_date"] != cursor.isoformat()
            or failed_end != failed_start):
            raise ValueError("failed window differs from cursor")
        for item in recorded:
            if not backfill or item not in validate_unretrievable_days(state):
                raise ValueError("unproven unretrievable day")
        if failed_start != cursor:
            if (not backfill or failed_start + timedelta(days=1) != cursor
                or state.get("consecutive_server_failures", 0) < 5
                or not any(item["date"] == failed_start.isoformat() for item in recorded)):
                raise ValueError("failure did not stop at the checkpoint")
        results = progress["window_results"]
        if progress["windows"] != len(results):
            raise ValueError("window count differs")
        completed_dates = []
        for result in results:
            start, end = date.fromisoformat(result["start"]), date.fromisoformat(result["end"])
            if end != start:
                raise ValueError("non-daily completed window")
            completed_dates.append(start)
        if results:
            last = state["last_completed_window"]
            if any(last.get(key) != value for key, value in results[-1].items()):
                raise ValueError("completed window differs from checkpoint")
        dates = sorted(completed_dates + [date.fromisoformat(item["date"]) for item in recorded])
        if dates:
            if (dates[-1] + timedelta(days=1) != cursor
                or any(b != a + timedelta(days=1) for a, b in zip(dates, dates[1:]))):
                raise ValueError("non-contiguous saved days")
        else:
            skip = progress["cursor_skip"]
            if (not backfill or state["cursor_skips"][-1] != skip or skip["to_date"] != cursor.isoformat()
                or date.fromisoformat(skip["from_date"]) >= cursor):
                raise ValueError("missing forward skip")
        return backfill, error
    except (OSError, KeyError, TypeError, ValueError, IndexError) as error:
        raise StaticReleaseError("部分進度證據與已完成游標不一致，拒絕提交") from error


def build_manifest(
    official_dir: Path,
    structured_dir: Path,
    *,
    allow_small_fixtures: bool = False,
    require_incremental: bool = False,
    allow_initial_building: bool = False,
    max_incremental_lag_days: int | None = None,
    max_official_snapshot_age_days: int | None = None,
    checkpoint_report: Path | None = None,
    nhi_rules: Path | None = None,
    nhi_status: Path | None = None,
) -> dict:
    if checkpoint_report and (require_incremental or allow_initial_building):
        raise StaticReleaseError("部分進度只可保存，不可作為發布預檢")
    official_dir = official_dir.resolve()
    structured_dir = structured_dir.resolve()
    source_manifest, bundles = validated_source_snapshot(
        official_dir / "raw",
        official_dir / "manifest.json",
        allow_small_fixtures=allow_small_fixtures,
    )
    snapshot_age_days = official_snapshot_age_days(source_manifest["created_at"])
    if max_official_snapshot_age_days is not None:
        if max_official_snapshot_age_days < 0:
            raise ValueError("官方來源 snapshot 年齡上限不可小於零")
        if snapshot_age_days > max_official_snapshot_age_days:
            raise StaticReleaseError(
                f"官方來源 snapshot 已 {snapshot_age_days} 天，"
                f"超過 {max_official_snapshot_age_days} 天門檻"
            )
    license_bundle = bundles["licenses"]
    active = active_catalog(license_bundle)
    state = json.loads((structured_dir / "state.json").read_text(encoding="utf-8"))
    if state.get("catalog_hash") != license_bundle.get("content_hash"):
        raise StaticReleaseError("續傳狀態使用的藥證清單不是目前版本")
    checkpoint = validate_checkpoint_report(checkpoint_report, structured_dir) if checkpoint_report else None
    backfill = summarize_backfill(structured_dir / "backfill-state.json", state,
                                  checkpoint[1] if checkpoint and checkpoint[0] else None)
    documents = sorted((structured_dir / "documents").rglob("*.json"))
    validate_downloaded_documents(structured_dir, state, active)
    summary = summarize_state(state, active, documents)
    parsed = load_documents(documents)
    text_count = sum(
        1 for number, document in parsed.items()
        if number in active and document.get("source_kind") == "tfda_structured_insert"
        and any(str(section.get("content_text") or "").strip() for section in document["sections"])
    )
    summary["structured_text_licenses"] = text_count
    summary["structured_coverage"] = text_count / len(active)
    if allow_initial_building and any(
        item.get("status") not in (TERMINAL_STATUSES | {"pending_per_license"})
        for item in state["items"].values()
    ):
        raise StaticReleaseError("續傳狀態仍有失敗或未知狀態，不能發布")
    incremental = summarize_incremental(
        structured_dir / "updates-state.json", license_bundle["content_hash"],
        checkpoint[1] if checkpoint and not checkpoint[0] else None,
    )
    if state.get("incremental_initialized") is True and not incremental["incremental_initialized"]:
        raise StaticReleaseError("既有增量更新游標遺失，不可退回初次建庫例外")
    initial_building = allow_initial_building and not summary["complete"] and not incremental["incremental_initialized"]
    if require_incremental and not incremental["incremental_initialized"] and not initial_building:
        raise StaticReleaseError("初次建庫完成後尚未建立增量更新游標")
    if max_incremental_lag_days is not None:
        if max_incremental_lag_days < 0:
            raise ValueError("增量落後天數上限不可小於零")
        lag_days = incremental["incremental_lag_days"]
        if not initial_building and (lag_days is None or lag_days > max_incremental_lag_days):
            raise StaticReleaseError(
                f"結構化仿單增量落後 {lag_days if lag_days is not None else '未知'} 天，"
                f"超過 {max_incremental_lag_days} 天門檻"
            )
    files = [
        *(path for path in official_dir.rglob("*") if path.is_file()),
        *(path for path in structured_dir.rglob("*") if path.is_file()),
    ]
    from tools.nhi.status import read_state
    rules, nhi_result = read_state(nhi_rules, nhi_status)
    nhi_meta = rules["meta"] if rules else None
    if nhi_rules:
        from tools.nhi.word_history import read_history
        root = Path(nhi_rules).parent
        versions, _ = read_history(root, rules)
        if versions:
            files.append((root / "word-history.json").resolve())
            files.extend(path.resolve() for path in (root / "versions").iterdir())
    for path in (nhi_rules, nhi_status):
        if path and path.exists():
            files.append(path.resolve())
    common_root = Path(os.path.commonpath([official_dir, structured_dir,
        *(path.resolve().parent for path in (nhi_rules, nhi_status) if path and path.exists())]))
    payload = validate_git_payload(files, common_root)
    return {
        "schema_version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "official_snapshot_id": source_manifest["snapshot_id"],
        "official_snapshot_created_at": source_manifest["created_at"],
        "official_snapshot_age_days": snapshot_age_days,
        "catalog_hash": license_bundle["content_hash"],
        "data_sha256": tree_hash(files, common_root),
        **nhi_result,
        "nhi_rules": nhi_meta,
        "nhi_rules_version_date": nhi_meta["version_date"] if nhi_meta else "",
        "partial_progress": checkpoint is not None,
        **payload,
        **summary,
        **incremental,
        **backfill,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--official-dir", type=Path, required=True)
    parser.add_argument("--structured-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--allow-small-fixtures", action="store_true")
    parser.add_argument("--require-incremental", action="store_true")
    parser.add_argument("--allow-initial-building", action="store_true")
    parser.add_argument("--max-incremental-lag-days", type=int)
    parser.add_argument("--nhi-rules", type=Path)
    parser.add_argument("--nhi-status", type=Path)
    parser.add_argument("--checkpoint-report", type=Path)
    parser.add_argument("--max-official-snapshot-age-days", type=int)
    args = parser.parse_args()
    manifest = build_manifest(
        args.official_dir,
        args.structured_dir,
        allow_small_fixtures=args.allow_small_fixtures,
        require_incremental=args.require_incremental,
        allow_initial_building=args.allow_initial_building,
        max_incremental_lag_days=args.max_incremental_lag_days,
        max_official_snapshot_age_days=args.max_official_snapshot_age_days,
        checkpoint_report=args.checkpoint_report,
        nhi_rules=args.nhi_rules,
        nhi_status=args.nhi_status,
    )
    atomic_json(args.output, manifest)
    print(json.dumps(manifest, ensure_ascii=False))


if __name__ == "__main__":
    main()
