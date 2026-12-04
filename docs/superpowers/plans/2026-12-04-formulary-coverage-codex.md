# Codex 任務書：院內品項仿單覆蓋保證

工作目錄：本 worktree，分支 `air/formulary-coverage`（已從 origin/main 開好）。先讀 `docs/superpowers/specs/2026-12-04-formulary-coverage-design.md`，以它為準。

## 硬性限制

- 公開 repo：任何檔案、測試 fixture、log、`$GITHUB_STEP_SUMMARY`、artifact 都不得含真實院內藥名或批價碼。測試只用合成資料。log 只印總數。
- 不改日期回補、增量、官方來源下載、Pages 發布邏輯；不動 `data-state` 分支格式。
- 不新增第三方依賴。
- 不 commit 到 main、不 push。完成後在分支上 commit（訊息結尾加 `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>` 不需要，照 repo 慣例即可）。

## 要做的事

1. `tools/pipeline/formulary_map.py`（新）
   - `read_mapping(path) / write_mapping(path, rows)`：UTF-8 CSV，欄位依規格，穩定排序（批價碼）。
   - `update_mapping(formulary_csv: bytes, mapping_rows, source_dir: Path, today) -> (rows, report)`：只為院內表新出現且未停用的批價碼新增列；既有列不動。院內 CSV 欄位：`批價碼,藥名,健保價,ATC碼,狀態`（另有其他欄忽略）。
   - 自動比對演算法照規格三步驟。資料來源：`source_dir/nhi_items.raw`（健保品項 CSV，欄位含 `藥品代號,藥品英文名稱,藥品中文名稱,成分,支付價,有效起日,有效迄日,ATC代碼,分類分組名稱,藥品代碼超連結`；許可證代碼在超連結 `licId=` 後）與 `source_dir/licenses.raw`（用 `tools.sources.official.build_bundle` 既有解析）。許可證代碼↔字號換算沿用 `static_release.license_code`／`LICENSE_PREFIX_CODES`，不要複製表格。
   - `priority_licenses(rows, state) -> list[str]`：`對應=藥證` 且 state 無該字號或狀態非終態（downloaded／no_document）的許可證字號。
   - `coverage(rows, formulary_csv, state, active_licenses, generated_at) -> dict`：依規格分類，只計院內表目前啟用的批價碼；輸出 `{generated_at, totals:{分類:數}, gap_total, gaps:[{批價碼,院內藥名,分類,許可證字號,候選}]}`。
   - `render_markdown(coverage) -> str`：給 issue 用，表格列出缺口。
   - CLI：`python -m tools.pipeline.formulary_map update|coverage ...`，參數用路徑；stdout 只印總數 JSON。
2. 接入逐張查詢：在 per_license 佇列排序處（目前 `formulary_priority.optional_priority` 被呼叫的地方），若提供院內許可證優先清單檔（環境變數 `FORMULARY_PRIORITY_FILE`，一行一個字號），這些字號排在最前，其餘維持現有順序。檔案不存在時行為與現在完全相同。
3. `.github/workflows/refresh-data.yml`
   - 在「Build initial labels…」前：若 `secrets.FORMULARY_MAP_DEPLOY_KEY` 有設定，`actions/checkout`（pinned SHA 與檔內其他 checkout 一致）`LCCtaiwan/tfda-formulary-map` 到 `$RUNNER_TEMP/formulary-map`，`ssh-key` 用該 Secret，`persist-credentials: true`；接著跑 `update` 產生新 mapping 與 `FORMULARY_PRIORITY_FILE`。
   - 在「Validate and describe the new data state」之後：跑 `coverage`，把 `mapping.csv`、`coverage.json`、`coverage.md` commit（bot 身分，同檔內既有 git config）並 push 到私人 repo main。push 失敗要讓 job 失敗並留下原因，但放在 data-state commit 之後，不影響已完成的資料提交。
   - Secret 未設定（例如 fork）時整段跳過，log 印「院內對照未設定，略過」。
4. 測試（`tests/test_formulary_map.py`，unittest，合成資料）：
   - 新批價碼才新增、既有與 `人工確認` 列不被覆蓋、停用列不計。
   - 三步比對各自命中；同價多候選 → 待確認；已註銷 → 待確認；透析液／TPN／試驗用藥／計價項目 → 不適用。
   - priority 清單只含未查過的藥證。
   - coverage 分類與 gap_total 正確；缺口 0 與非 0。
   - 優先清單檔存在時排序、不存在時與原排序相同。
   - workflow guard：`tests/test_workflow_guards.py` 增加檢查——私人 repo 步驟有 Secret 條件、push 步驟在 data-state commit 之後、log 不 echo mapping 內容。
5. 更新 `docs/develog.md` Completed Work 與 `CHANGELOG.md`（簡短）。

## 驗收指令

```
python3 -m unittest discover -s tests -q
node --test tests/*.test.mjs   # deployed-smoke 需 Playwright 可略
```

完成時回報：改了哪些檔、測試結果、任何未完成或偏離規格之處。
