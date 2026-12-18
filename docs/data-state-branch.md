# 健保給付與電子仿單查詢資料分支

這是 `data-state` 專用分支，不是網站程式碼分支。它只保存已驗證且可續傳的官方公開資料，包含後續日期窗失敗前已完整完成的進度。

- 不要直接編輯這個分支。
- 不要把病人資料、密碼或 token 放進來。
- `official/current/raw/` 是九組同一次驗證通過的官方原始 ZIP／JSON／CSV；不保存可由原始檔重建的 normalized 複本。
- `nhi/rules.json` 是本專案已驗證的健保給付規定，含 Word 章節原文、版本、來源網址及 Word／PDF 雜湊；每日先下載驗證，再和整批資料一起保存。健保更新失敗保留前一版，仿單仍獨立更新。`data-state-manifest.json` 也涵蓋它的雜湊、容量與版本日期。首次失敗沒有此檔時，仍可發布仿單，健保區明示尚未取得，不產生空條文。
- `nhi/versions/YYYY-MM-DD.txt` 永久保存各版 Word 文字，不含原檔二進位。對應的 `nhi/word-history.json` 保存 Word 指紋、文字指紋與相鄰版本差異索引，首版異動清單為空。隨整批資料提交，重算一致才發布。
- `nhi/status.json` 記錄健保最近嘗試的 `nhi_rules_status`、`nhi_rules_last_error`、`nhi_rules_last_checked_at`；成功／失敗都和整批仿單資料一起保存，另納入 manifest 雜湊及容量。健保失敗會 warning，但不改變仿單失敗、部分進度保存或自動發布的原有判定。
- `structured/` 是依藥證分片保存的結構化仿單與續傳狀態。
- `data-state-manifest.json` 記錄分母、完成數、涵蓋率與資料雜湊；產生前會重驗九個 raw，也會逐張核對 downloaded 狀態、分片路徑與內容藥證。
- `structured/backfill-state.json` 記錄手動日期回補的原起始日、固定完整日終點、下一日期、完成狀態及最後完成窗文件數／bytes。完成才把無已知文件的有效藥證設 no_document，並銜接 updates-state；日期回補不用院內排序。另有明確手動向前跳日的 cursor_skips 紀錄。後續窗失敗時可驗證並原子保存前面成功日，狀態 last_error 保留失敗日期與原因；下一輪從失敗起日續跑。
- `structured/state.json` 記錄逐藥證建庫；`structured/updates-state.json` 記錄下一個日期更新日；回補與增量皆一天一窗，起訖日相同。初次建庫未完成時可先發布而暫無增量游標；已有游標時必須最多落後 14 天，完成初次建庫後缺游標仍拒絕；九來源 snapshot 也必須在 14 天內，兩者分開檢查。
- 沿用既有 snapshot 時，資料 workflow 會在任何仿單 API 請求前檢查 SHA、筆數、網址與年齡；超過 14 天時不執行仿單同步，手動必須重新選 `refresh_all_nine`；已授權排程則自動更新缺少或過期 snapshot。
- 日期回補／增量有安全進度標記時，workflow 會以本輪 checkpoint report 核對同日起訖、連續完成日、游標及失敗日期，再執行全部來源、文件、雜湊與容量檢查，通過才原子 commit／push；整輪仍失敗且不自動發布。沒有進度、寫入失敗、驗證失敗或強制終止時不保證保存。一般發布仍拒絕 last_error，保存進度不等於通過發布。
- 後續逐批補仿單預設沿用這個分支的九來源 snapshot；沿用前仍會完整重驗，不會每 25 張重複下載九份大型資料。
- `approved-app.json` 只由人工核准部署及 smoke 成功後寫入完整 app SHA、environment 與 run 證據；自動資料部署不修改。請勿手動編輯，部署時以目前分支最新紀錄判定是否需 reviewer。
- 院內 CSV 與 Secret 網址永不存入本分支，只允許 log 合計；官方資料本身保持原內容。
- commit 前會拒絕任何超過 95 MiB 的單一檔案，避免碰到 GitHub 一般 Git 單檔限制。

程式碼、操作說明與發布工作位於 `main` 分支。
