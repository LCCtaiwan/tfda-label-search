# 交接前清理候選（只列出，未刪除）

本輪未查看 `.git`，沒有列出實際分支或判斷是否合併；以下分支名稱只來自專案既有紀錄。請 Claude 在提交 C-042 後，以 Git 確認無未合併工作再決定。本輪不代刪。

| 候選 | 原因／處理前確認 |
| --- | --- |
| `site/`、`output/`、`test-results/`、`playwright-report/`、`__pycache__/` | 都是可重建產物／快取，既有 `.gitignore` 已涵蓋；其中舊失敗 trace 可能仍有排查價值，先確認不用。 |
| `node_modules/`、`.npm-cache/` | 安裝依賴與快取，不交付 Git；交接機器需自行安裝。不需為本輪刪除。 |
| `docs/capacity-study.md`、`docs/completion-audit.md` | 主要是舊 Pagefind／全文搜尋驗收，現行不用；可保留為歷史附件或另行歸檔，不應當作新方案測試通過證據。 |
| `docs/integration.md`、`docs/goal-2026-11-25-structured-first-run.md` | 含舊整合／初次上線流程，交接前核對是否已由 README、data-api 與部署手冊取代；保留仍有用的證據。 |
| `DEVLOG.md` | 另一份跨專案摘要，和 `docs/develog.md` 有不同目的；可由維護者決定是否歸檔，避免主管誤認是最新完整記錄。 |
| `air/oversize-day`、`air/lookup-view`、`air/structured-only` | 歷史紀錄提及，未驗證現在是否存在、已合併或仍有獨有修改。請 Claude 查證後再清理。 |

`air/nhi-merge` 是使用者指定本輪工作分支，不列為可刪；`data-state`、`main`／`master` 亦不列為清理候選。

本輪已依明確要求移除的只有過時移植材料：`tools/nhi/template.html`、`tools/nhi/SOURCE-update-nhi-lookup.yml` 與 `tests/nhi_port/test_nhi_*.py`，必要條件已在新測試重寫。沒有刪除其他舊檔或分支。
