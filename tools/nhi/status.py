"""Persist the independent NHI check result without touching validated rules."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.nhi.build_nhi_lookup import read_rules
from tools.sources.official import atomic_write

STATUS_FIELDS = ("nhi_rules_status", "nhi_rules_last_error", "nhi_rules_last_checked_at")


def validate_status(payload: dict) -> dict:
    if payload.get("schema_version") != 1 or payload.get("nhi_rules_status") not in {"ready", "failed"}:
        raise ValueError("健保更新狀態格式錯誤")
    error = payload.get("nhi_rules_last_error")
    if not isinstance(error, str) or (payload["nhi_rules_status"] == "failed") != bool(error.strip()):
        raise ValueError("健保更新狀態與錯誤訊息不一致")
    checked = datetime.fromisoformat(payload["nhi_rules_last_checked_at"])
    if checked.tzinfo is None:
        raise ValueError("健保更新檢查時間缺少時區")
    return {field: payload[field] for field in STATUS_FIELDS}


def read_state(rules_path: Path | None, status_path: Path | None) -> tuple[dict | None, dict]:
    status = validate_status(json.loads(status_path.read_text(encoding="utf-8"))) if status_path else None
    rules = read_rules(rules_path) if rules_path and rules_path.exists() else None
    if not rules and ((rules_path and not status) or (status and status["nhi_rules_status"] != "failed")):
        raise ValueError("健保條文缺檔，且沒有失敗狀態；不可當作成功")
    if status is None:
        # Legacy validated versions have no record of the latest attempted check.
        status = {"nhi_rules_status": "unknown" if rules else "unavailable",
                  "nhi_rules_last_error": "", "nhi_rules_last_checked_at": ""}
    return rules, status


def record_result(result_path: Path, exit_code: int, output: Path) -> dict:
    message = f"健保更新程序失敗（exit {exit_code}），未取得有效結果；保留既有條文"
    state = "failed"
    try:
        result = json.loads(result_path.read_text(encoding="utf-8"))
        if not isinstance(result.get("message"), str) or result.get("status") not in {"ready", "failed"}:
            raise ValueError("結果格式錯誤")
        if exit_code == 0 and result["status"] == "ready":
            state, message = "ready", ""
        elif result["status"] == "failed" and result["message"].strip():
            message = result["message"]
    except (OSError, ValueError, TypeError, AttributeError):
        pass  # The explicit failed record above covers crashes before a result exists.
    payload = {"schema_version": 1, "nhi_rules_status": state,
               "nhi_rules_last_error": message,
               "nhi_rules_last_checked_at": datetime.now(timezone.utc).isoformat()}
    validate_status(payload)
    atomic_write(output, payload)
    return payload


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--result", type=Path, required=True)
    parser.add_argument("--exit-code", type=int, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    status = record_result(args.result, args.exit_code, args.output)
    if status["nhi_rules_status"] == "failed":
        warning = status["nhi_rules_last_error"].replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
        print(f"::warning::健保條文更新失敗，仿單更新繼續：{warning}")
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with Path(summary).open("a", encoding="utf-8") as handle:
            handle.write("\n## 健保條文更新結果（與仿單獨立）\n\n```json\n")
            handle.write(json.dumps(status, ensure_ascii=False, indent=2) + "\n```\n")
    print(json.dumps(status, ensure_ascii=False))


if __name__ == "__main__":
    main()
