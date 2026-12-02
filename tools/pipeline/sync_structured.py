#!/usr/bin/env python3
"""Run either one initial license batch or bounded incremental update windows."""

from __future__ import annotations

import argparse
from datetime import date
import json
import os
import re
from pathlib import Path
import sys
from typing import Callable

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from tools.inserts.tfda_structured import Query, fetch_xml
from tools.pipeline.fetch_structured import RateLimiter, fetch_batch, state_value
from tools.pipeline.fetch_updates import UpdateBatchError, closed_through_date, fetch_date_xml, fetch_updates, read_backfill_state
from tools.pipeline.static_release import active_catalog, atomic_json
from tools.sources import official


class IncrementalAuthorizationError(RuntimeError):
    """The next date-window request was not explicitly authorized."""


def sync_structured(
    license_source: Path,
    output_dir: Path,
    *,
    max_initial_items: int = 100,
    max_update_windows: int = 1,
    allow_incremental: bool = False,
    request_delay: float = 2.0,
    through_date: date,
    fetch_initial: Callable[[Query], bytes] = fetch_xml,
    fetch_incremental: Callable[[Query], bytes] = fetch_date_xml,
    fetch_mode: str = "per_license",
    backfill_start_date: date | None = None,
    backfill_skip_to_date: date | None = None,
    max_backfill_windows: int = 1,
    scheduled: bool = False,
) -> dict:
    if fetch_mode not in ("per_license", "date_backfill", "retry_failed_days"):
        raise ValueError("fetch_mode 必須是 per_license、date_backfill 或 retry_failed_days")
    backfill_path = output_dir / "backfill-state.json"
    backfill = read_backfill_state(backfill_path)
    if backfill_skip_to_date and (scheduled or fetch_mode != "date_backfill" or (backfill and backfill["complete"])):
        raise ValueError("backfill_skip_to_date 只允許手動、未完成的日期回補")
    state_path = output_dir / "state.json"
    previous = json.loads(state_path.read_text()) if state_path.is_file() else {}
    if previous.get("backfill_complete") and not (backfill and backfill.get("complete")):
        raise ValueError("已完成的日期回補游標遺失或不一致")
    if backfill and backfill["complete"] and not (output_dir / "updates-state.json").is_file():
        raise ValueError("日期回補完成後的增量游標遺失")
    if fetch_mode == "retry_failed_days":
        if scheduled:
            raise ValueError("retry_failed_days 只允許手動執行")
        if not allow_incremental:
            raise IncrementalAuthorizationError("重查失敗日須另行明確授權日期查詢")
        return {"schema_version": 1, "phase": "retry_failed_days", "backfill": fetch_updates(
            license_source, output_dir, start_date=None, through_date=through_date,
            request_delay=request_delay, fetch=fetch_incremental, backfill=True, retry_failed_days=True,
        )}
    if backfill and backfill["complete"] and (scheduled or fetch_mode == "date_backfill"):
        if not allow_incremental:
            raise IncrementalAuthorizationError("日期回補已完成，接續增量仍須另行明確授權")
        bundle = official.build_bundle("licenses", license_source.read_bytes(), allow_small=True)
        state = state_value(state_path, bundle["content_hash"])
        for number, item in active_catalog(bundle).items():
            state["items"].setdefault(number, {
                "status": "pending_per_license" if backfill.get("unretrievable_days") else "no_document",
                "license_code": item["license_code"],
                "checked_at": backfill["completed_at"],
            })
        atomic_json(state_path, state)
        limiter = RateLimiter(request_delay)
        report = {"schema_version": 1, "phase": "incremental", "incremental": fetch_updates(
            license_source, output_dir, start_date=None, through_date=through_date,
            max_windows=8 if scheduled else max_update_windows,
            request_delay=request_delay, fetch=fetch_incremental, limiter=limiter,
        )}
        current = json.loads(state_path.read_text())
        if scheduled and any(item.get("status") == "pending_per_license" for item in current["items"].values()):
            report["per_license"] = fetch_batch(
                license_source, output_dir, max_items=500, request_delay=request_delay,
                recheck_no_document_days=None, fetch=fetch_initial, limiter=limiter,
            )
        return report
    if fetch_mode == "date_backfill":
        if not allow_incremental:
            raise IncrementalAuthorizationError("日期回補須另行明確授權；每窗回傳份數由 TFDA 決定")
        return {"schema_version": 1, "phase": "date_backfill", "backfill": fetch_updates(
            license_source, output_dir, start_date=backfill_start_date,
            through_date=through_date, max_windows=max_backfill_windows,
            request_delay=request_delay, fetch=fetch_incremental, backfill=True,
            skip_to_date=backfill_skip_to_date,
        )}
    incremental_initialized = (output_dir / "updates-state.json").is_file()
    initial = fetch_batch(
        license_source,
        output_dir,
        max_items=max_initial_items,
        request_delay=request_delay,
        recheck_no_document_days=None if incremental_initialized else 30,
        fetch=fetch_initial,
    )
    report = {"schema_version": 1, "phase": "initial", "initial": initial}
    if not initial["complete"]:
        return report

    # Commit the final initial batch first. This avoids making another request
    # immediately after its last per-license request and gives a clean checkpoint.
    if initial["attempted"]:
        report["phase"] = "initial_complete"
        return report

    first_update = date.fromisoformat(initial["initial_started_on"])
    if not (output_dir / "updates-state.json").is_file() and first_update > through_date:
        report["phase"] = "waiting_for_closed_day"
        report["incremental"] = {
            "windows": 0,
            "documents": 0,
            "updated_licenses": 0,
            "ignored_inactive": 0,
            "next_date": first_update.isoformat(),
            "complete": True,
            "remaining_days": 0,
        }
        return report

    if not allow_incremental:
        raise IncrementalAuthorizationError(
            "下一步是 TFDA 日期增量查詢；每日回傳的仿單份數由 TFDA 決定，"
            "必須另行明確授權"
        )
    report["phase"] = "incremental"
    report["incremental"] = fetch_updates(
        license_source,
        output_dir,
        start_date=first_update if not (output_dir / "updates-state.json").is_file() else None,
        through_date=through_date,
        max_windows=max_update_windows,
        request_delay=request_delay,
        fetch=fetch_incremental,
    )
    return report


def backfill_date(value: str) -> date | None:
    if not value:
        return None
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise argparse.ArgumentTypeError("backfill_start_date 必須是 YYYY-MM-DD")
    try:
        return date.fromisoformat(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError("backfill_start_date 不是有效日期") from error


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--license-source", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--scheduled", choices=("true", "false"), default="false")
    parser.add_argument("--fetch-mode", choices=("per_license", "date_backfill", "retry_failed_days"), default="per_license")
    parser.add_argument("--backfill-start-date", type=backfill_date, default=None)
    parser.add_argument("--backfill-skip-to-date", type=backfill_date, default=None)
    parser.add_argument("--max-backfill-windows", type=int, choices=(1, 30, 100, 300, 600), default=1)
    parser.add_argument("--max-initial-items", type=int, default=100)
    parser.add_argument("--max-update-windows", type=int, default=1)
    parser.add_argument(
        "--incremental-authorization",
        choices=("authorized", "not_authorized"),
        default="not_authorized",
    )
    parser.add_argument("--request-delay", type=float, default=2.0)
    parser.add_argument("--through-date", type=date.fromisoformat)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    try:
        report = sync_structured(
            args.license_source,
            args.output_dir,
            scheduled=args.scheduled == "true",
            fetch_mode=args.fetch_mode,
            backfill_start_date=args.backfill_start_date,
            backfill_skip_to_date=args.backfill_skip_to_date,
            max_backfill_windows=args.max_backfill_windows,
            max_initial_items=args.max_initial_items,
            max_update_windows=args.max_update_windows,
            allow_incremental=args.incremental_authorization == "authorized",
            request_delay=args.request_delay,
            through_date=args.through_date or closed_through_date(),
        )
    except UpdateBatchError as error:
        report = {"schema_version": 1, "partial_progress": error.progress is not None,
                  "progress": error.progress, "error": str(error)}
        atomic_json(args.report, report)
        if error.progress is not None and os.environ.get("GITHUB_OUTPUT"):
            with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
                output.write("partial_progress=true\n")
        print(str(error), file=sys.stderr, flush=True)
        raise SystemExit(1) from error
    atomic_json(args.report, report)
    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()
