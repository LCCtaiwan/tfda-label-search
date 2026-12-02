# GitHub Pages 部署

## C-032：查詢顯示版與日期回補

現行 UI 規格以 [spec-lookup.html](spec-lookup.html) 為準：只用 `q` 查藥品基本資料，單筆直接開啟；新增 `license` 深連結，沒有全文搜尋或 AND／OR／NOT。Pagefind 套件、建置及其測試已移除；建置改為 `node scripts/build-lookup.mjs`。CI 及正式發布 smoke 已更新，smoke 會依實際索引優先選有仿單的藥證，檢查 `?q=` 與 `?license=` 均直接開啟、章節原文／目錄可見、390px 無橫向捲動與 console error。

公開索引 `data/catalog.json` 是 schema 2：`columns` 配合 `rows`，只留藥證、中英文名、成分、健保碼、ATC、仿單路徑。無結構化文字者路徑為空，沒有個別 JSON。索引超過 **10 MB（10,000,000 bytes）** 建置失敗，先分片再發布。網站實際檔案總和超過 **900 MB（900,000,000 bytes）** 時候選版及 publication preflight 失敗，舊版不切換。`release-audit` 的 manifest／preflight 與主管摘要均列網站容量、索引容量及每份結構化仿單平均 bytes；平均值只代表本批資料，不能代替全量量測。只有 `site/` 上傳 Pages，raw、內部 documents bundle 不在公開網站。

### 手動日期回補

1. 保留既有 TFDA 變數授權、九來源 snapshot 驗證與 14 天限制。第一次仍須 `refresh_all_nine`，之後可用已驗證 snapshot；本輪沒有正式 API 實測。
2. 選 `fetch_mode=date_backfill`；首次填 `backfill_start_date=YYYY-MM-DD`，不預設或猜官方最早日期。先選 `max_backfill_windows=1`，再依量測決定 30／100／300／600 天。參數名稱沿用 windows，但現在一天就是一窗，`startdate=enddate`；`window_results` 逐筆列出已完成日期。`max_items` 只管逐張模式，不限制每日回傳文件份數。
3. 必須同時勾 `authorization_ack` 與 `incremental_authorization_ack`。仍需 `TFDA_API_CALLS_AUTHORIZED=true`；沒有完整授權就停止，不呼叫日期 API。日期窗可以一次回傳很多份，不能把「一窗」當「一張」。
4. 日期回補與每日增量都只查一天（起訖日相同），逐日下載、解析與保存，不累積多日原始回應。日期 read timeout **240 秒**，逐張 **45 秒**。逾時、連線錯誤、429／5xx、HTML 錯誤頁（回應開頭 `<!DOCTYPE html` 或 `<html`）與 `aspxerrorpath` 轉址最多再試兩次，退避 2／4 秒；429／5xx 尊重 Retry-After（最多 60 秒）。所有請求含重試維持至少 2 秒間隔。日期回補重試耗盡時，只有 HTML 錯誤頁／aspxerrorpath、timeout 或 HTTP 5xx 會記入 `unretrievable_days`（date、error、attempts、last_tried_at），游標前進一天並繼續。連續 **5 天**失敗才停止整輪，五天均留下紀錄及前進後的游標；連敗數跨批保留，成功日歸零。HTTP 429、其他連線／授權錯誤在既有重試耗盡後仍停止；XML 解析、完整性及 64 MiB 超限立即停止，不記作空資料或可略過日。增量維持原規則：重試耗盡仍停在該日。每次 log 保留起訖日、attempt、documents、response_bytes、elapsed_seconds 及錯誤；summary 保留成功日的 `window_results`。每個回應仍有 **64 MiB** 硬上限，超限不跳日、不提高上限。refresh job 時限 **330 分鐘**；600 天以每次約 2 秒間隔加 15 秒回應估計約 170 分鐘，保留驗證與保存餘裕；不是保證所有請求都逾時重試仍能完成。
5. 游標存在 `structured/backfill-state.json`：`start_date`、`closed_through_date`、`next_date`、`complete`、最後完成窗／bytes。終點固定為第一次啟動時的臺灣上一個完整日；續跑起始日留白或與原值一致，不可悄悄改日跳過歷史。重抓官方 snapshot 會更新 catalog hash，不重設日期游標。若明確決定略過一段歷史，只在手動 date_backfill 填 backfill_skip_to_date=YYYY-MM-DD；必須尚未完成、嚴格晚於 next_date 且不超過固定終點。留白不跳過；同日、倒退、完成後、排程或逐張模式皆拒絕。狀態 cursor_skips 與 log／report 會記錄 from_date、to_date、recorded_at，略過的日期不能視為已查證無文件。
6. 用既有 `newest_document` 選每張有效藥證最新仿單，舊窗不覆蓋較新版本；非有效藥證只記合計、不發布。回補過程不提早把未看到的藥證標成無仿單，也不讀取院內 Secret 或清單。
7. 游標跨過固定終點後標 `complete=true`。沒有失敗日紀錄時，無已知下載文件的有效藥證沿用 `no_document`；只要仍有 `unretrievable_days`，這些藥證一律改為 `pending_per_license`，等待逐張查證。已下載者保留 `downloaded` 及較新文件。同步建立／銜接 `updates-state.json`，不倒退既有增量游標。下一輪日期模式走既有增量；排程先跑最多 3 天增量，再逐張補待查藥證（500 張／輪），直到沒有待補；發布仍受既有增量 14 天限制；落後天數是 next_date 至臺灣上一個完整日的未完成日數，不乘以窗長。
8. 成功日先完整解析並選好各藥證版本，再寫文件、建庫狀態與游標。若後續請求失敗，CLI 仍 exit 1 並留下清楚錯誤；只有本輪已有成功窗、已記錄的伺服器失敗日或明確跳日，且失敗窗尚未寫入文件時，才輸出 partial_progress=true。workflow 據此繼續驗證及一次原子 commit／push 已完成進度，一般錯誤游標停在失敗日期；五日連敗則停在已記錄第五日的下一天。structured-sync.json 留下本輪完成窗及錯誤，狀態保留 last_error，下一輪從已保存游標續跑。沒有進度、文件寫入失敗或完整性驗證失敗時不提交。

部分進度只可用 --checkpoint-report 配合本輪報告驗證：必須核對每窗起訖同日、成功日與已記錄失敗日合起來連續、最後完成窗、失敗日期及 next_date；五日連敗另核對已記錄第五日及前進游標；只有明確跳日但零成功窗時，另核對 cursor_skips。九來源、SHA／筆數、文件／downloaded 對應與 95 MiB 保護仍全部執行。這個選項只供保存進度，不能搭配發布預檢；一般發布仍拒絕 last_error。失敗的 refresh 不產生成功排程 provenance，也不觸發自動發布。人工取消或 job 被強制終止不保證執行保存步驟。

排程不自動開始歷史回補：若回補尚未完成，保持既有 500 張逐張／最多 3 天增量行為；已完成則先做最多 3 天增量，再逐張查待補藥證，最多 500 張／輪。手動 `fetch_mode=per_license` 仍可選 5／25／50／100／500 張。逐張模式將 `pending_per_license` 排最前，同組內仍照院內優先順序；沒有待查項目就不讀取院內清單、不呼叫逐張 API。其他授權與首次／同版自動發布政策不變。若游標錯誤、遺失或不一致，停止檢查，不手改資料假裝完成。

### 手動重查失敗日期與涵蓋揭露

選 `fetch_mode=retry_failed_days`，同時勾選兩項下載／日期授權。只讀取既有 `backfill-state.json` 的失敗日，每個記錄日**只請求一次**，沒有當日重試；不以 max_backfill_windows 或 max_items 截斷。成功日會照既有最新版本規則寫入文件，並移除失敗紀錄；仍為伺服器錯誤者更新 attempts=1、error 與 last_tried_at 並保留。其他錯誤立即停止。此模式不改前進游標、固定終點、完成狀態或增量游標，也不把原有待補藥證自動改成 no_document；它們仍由逐張查證。回補未完成或完成後都可執行，排程不能使用此模式。

`data-state-manifest.json`、release 涵蓋報告、公開 `data/coverage.json` 與核准摘要新增 `unretrievable_day_count`、`pending_per_license_licenses`。公開頁首另顯示「日期查詢失敗 N 天｜待逐張查詢 M 張藥證」，這是建置時固定的實際計數。待補狀態不計入已查證張數，也不增加結構化文字涵蓋率；允許在揭露缺口下發布，九來源、文件對應、容量、未解決 last_error 與 14 天增量限制仍全部保留。五日連敗的部分進度只能保存，不能拿來發布；先續跑成功或重查恢復對應失敗日。

瀏覽器離線驗證：`node scripts/prepare-e2e.mjs` 後執行 `node node_modules/@playwright/test/cli.js test`，需本機可 bind 127.0.0.1 且已有 Chromium。本輪沙箱拒絕伺服器 bind，尚未執行 18 項 Chromium，需 Claude 在可用環境重跑；Node／Python 通過不等同視覺驗收。發布 smoke 也先點「全部章節」，再核對可見目錄、頁內連結及章節展開；`q` 與 `license` 都必須直開同一張藥證。


## 更新與發布

`refresh-data.yml` 保存完整成功批次到 data-state；日期回補與增量的後續請求失敗時，也會驗證並原子保存前面已完成的安全進度，整輪仍為失敗。`deploy-pages.yml` 讀取不可變的 app/data SHA，重驗來源、資料與網站後才發布。初次建庫未完成也可發布，不再要求 98% 結構化文字涵蓋率。網站顯示「逐步補齊中：已有結構化仿單 X／有效藥證 Y（Z%）」與官方資料最後更新日期，並保留 `coverage.json`。

資料完整性關卡仍包括九來源網址、SHA-256、原始／整理筆數、downloaded 仿單路徑及藥證一致、結構化文字來源、無 PDF／官方檔案備援連結、食藥署備援頁僅允許 `https://mcp.fda.gov.tw/im_detail_1/<編碼藥證>`、95 MiB 單檔保護、同義詞及發布權利／署名檢查。九來源 snapshot 必須不超過 14 天。初次建庫尚未完成且沒有增量游標時，允許先發布；一旦已有游標，就算有新增藥證尚未補完，也須通過游標格式、來源版本、無未解決錯誤及落後不超過 14 天。初次建庫完成卻沒有游標仍會停止，須再跑一次獲授權的增量更新。

GitHub Actions cache 不是權威資料。`data-state` 只保存官方 raw、續傳狀態、結構化仿單、已驗證健保規定 `nhi/rules.json` 及核准紀錄，不重複保存 normalized 資料；超過 95 MiB 先停下評估儲存方式，不能繞過保護。失敗不會用空資料覆蓋上一個已驗證版本。

依使用者提供的 GetDrugDoc 實測：2024-03-05 為 9 份／8.6 MB／5.6 秒，2025-06-10 為 6 份／19 MB／8 秒，2026-11-20 為 23 份／23 MB／13.6 秒。2022-04-30..2022-05-09 的十日查詢約兩分鐘後回 HTML 錯誤頁（HTTP 200，或 302 至 aspxerrorpath），因此不再使用多日窗；這些是使用者量測，本輪沒有連外重測。

## Claude 一次性設定

1. 審查本次差異、重跑離線與 Chromium 測試，提交並把核准的程式／workflow 放到 repository 預設分支（通常 `main`）。排程與 `workflow_run` 需要 workflow 已在預設分支。這份文件不表示本機已替你操作 GitHub。
2. Settings → Pages → Source 選 **GitHub Actions**。Settings → Actions → General 確認工作可使用 `GITHUB_TOKEN` 寫入 `data-state`，且分支規則允許這兩個 workflow 的 bot 正常推送；不用 PAT。
3. Settings → Environments 建立 **`github-pages`**：Required reviewers 加入使用者本人的 GitHub 帳號（本案 `LCCtaiwan`）。使用者要核准自己發起的 run，因此 **Prevent self-review 不勾選**。有 reviewer 才能設下方的確認變數；不得用變數代替真正的環境保護。
4. 建立 **`github-pages-auto`** environment：**不設 Required reviewers、不設 wait timer**；部署分支規則允許預設分支。`github-pages` 也要允許實際發起人工發布的分支；一般統一從 `main` 執行。兩個 environment 都必須能發布 Pages。
5. Settings → Secrets and variables → Actions → **Variables** 設定以下 repository variables（不是 environment variables）：

| 變數 | 值與用途 |
|---|---|
| `TFDA_API_CALLS_AUTHORIZED` | `true` 才可下載；關閉設 `false` |
| `TFDA_SCHEDULE_AUTHORIZED` | 日更授權後設 `true`；初次五張試跑先設 `false` |
| `SUPERVISOR_APPROVAL_CONFIGURED` | 確認 `github-pages` reviewer 生效後才設 `true` |
| `PUBLICATION_AUTHORIZED` | 明確同意公開後設 `true`；`false` 會阻止人工與自動部署 |

6. 同頁 **Secrets** 可選設 **`FORMULARY_CSV_URL`**：能回傳 UTF-8 CSV 的 HTTPS 網址，包含 `藥名,ATC碼,狀態` 表頭，可有額外欄位。此網址只存 secret，不放 repository variable、程式或文件。沒有 secret、下載失敗、過大或格式錯誤會警告後照原順序，不停止官方更新。

院內 CSV 僅在下載程序記憶體中使用；`狀態=停用` 忽略。待處理藥證依「院內藥名括號內商品名（排除成分詞）與官方英文品名相符 → 英文成分名相符 → 僅 ATC 相符 → 其餘」排序，每層維持原順序（院內 ATC 可能是舊碼或空白，故只作輔助）。英文比對為完整 token、不分大小寫，排除 tablet 等通用劑型詞。官方 ATC／名稱來自已驗證 NHI、藥證與成分資料，不用院內清單修改公開內容。CSV、網址、藥名及比對明細不寫 repo、`data-state`、artifact、release 或 log；只輸出 `priority tier1: N` 等合計，網站不標示院內品項。

Required reviewer 的可用性取決於 repository 可見度與 GitHub 方案；若設定頁沒有這個功能，先解決環境保護，不可直接把確認變數設為 `true`。

## 初次試跑與首次發布

1. 先設 `TFDA_API_CALLS_AUTHORIZED=true`、`TFDA_SCHEDULE_AUTHORIZED=false`。Actions → **Refresh TFDA data state** → Run workflow（選已審查分支）：`max_items=5`、`official_source_mode=refresh_all_nine`、`max_update_windows=1`、`authorization_ack=true`、`incremental_authorization_ack=false`。
2. 查 run summary、來源預檢、`pending_licenses`、涵蓋數與 `data-state` commit。若只授權這次五張，結束立刻把 API variable 改回 `false`。
3. 取得後續授權後，可手動選 `max_items=500`、`reuse_existing`、一個日期窗；手動仍要勾 `authorization_ack`。初次建庫中不需要增量勾選；準備進入日期增量時，另行授權後勾 `incremental_authorization_ack`。選項也保留 25／50／100。手動沿用過期或缺少 snapshot 會停止，須明確改選 `refresh_all_nine`，不會自行擴大下載。
4. 確認發布兩個 variable 均為 `true`。Actions → **Build and approve TFDA Pages** → Run workflow：`app_ref=main`、`data_ref=data-state`（也可填已審查完整 SHA）。可邊建庫邊首次上線。
5. 等 build 的單元、Chromium、來源／資料及發布檢查全綠，打開 run summary 的主管摘要與 `release-audit-<run id>`，核對兩個完整 SHA、涵蓋、官方資料日期、缺件與同義詞。
6. 首次發布會停在 **`github-pages`**。使用者登入 GitHub，在該次 run 按 **Review deployments → 勾 github-pages → Approve and deploy**。有問題按 Reject。程式 SHA 改變及所有手動發布／回滾也走這個核准流程。`github-pages` artifact 上傳後保留 7 天，人工核准須在這 7 天內完成；逾期請重新執行 **Build and approve TFDA Pages**。
7. 部署後執行既有手機 Chromium smoke：核對 release ID、app/data SHA、涵蓋目錄、資料時間，並用正式藥證深連結搜尋。查看 `deployment-smoke-<run id>` 的 `ready=true`。
8. **人工核准的部署和 smoke 都成功後**，`record-approved-app` 才在 `data-state/approved-app.json` 寫入 app SHA、repository、`github-pages`、deployment run ID／attempt，並以獨立 commit 留證。到對應 run 可核對 environment 核准與 smoke。不要手動建立或修改這個檔；寫入失敗就仍視為待核准，下次手動發布重跑。它和 refresh 使用同一組 concurrency，避免互相覆寫。

## 每日補齊與自動發布

明確授權日更後，同時設 `TFDA_API_CALLS_AUTHORIZED=true`、`TFDA_SCHEDULE_AUTHORIZED=true`。每天 UTC `23 2 * * *`，即臺灣 **10:23** 執行（GitHub 排程可能延後）。排程取代手動勾選；缺任一授權都會在官方下載前停止。

排程固定初次建庫上限 500 張、間隔 2 秒、日期增量最多追補 3 天，每天獨立一窗。沿用九來源 snapshot，只有缺少或年齡超過既有 14 天限制時自動重抓全部九來源；重抓失敗不提交半套資料。其他損壞或格式錯誤照樣停止。未使用日期回補時，初次逐張與日期增量仍分兩階段：初次完成的那輪先存 checkpoint，下一輪才開始增量。日期回補完成後的排程則每輪先做增量、再逐張補 pending_per_license（最多 500 張），兩階段共用限速器，交界仍至少間隔 2 秒；一天回傳的文件份數由 TFDA 決定，不受 500 張限制。保留 Retry-After、限速及續傳狀態。

只有成功的 **scheduled** refresh 會觸發發布。refresh 保存小型 `scheduled-refresh-revisions` artifact（只有 run ID、event、app/data SHA），部署核對同 repository、預設分支、成功 schedule run、不可變 SHA，並讀取當前 `data-state` 的最後人工核准紀錄。**同一個已核准 app SHA** 且所有檢查通過，才走無 reviewer 的 **`github-pages-auto`**。首次、SHA 改變或核准紀錄缺少／損壞，改走 reviewer；來源證據不符則直接停止。手動 refresh 不會觸發自動發布；自動部署不改寫核准紀錄。

停日更：把 `TFDA_SCHEDULE_AUTHORIZED=false`；停全部下載再把 `TFDA_API_CALLS_AUTHORIZED=false`。停發布：`PUBLICATION_AUTHORIZED=false`。這些鎖不會撤回已在進行中的請求／已發布網站；必要時在 Actions 取消正在執行的 run。

## 回滾與異常

從上一個正常 `release.json` 或 audit 找到 app/data 完整 SHA，手動執行發布並填入兩個 SHA，重新檢查、人工核准與 smoke。不 force push、不刪舊正常版本。smoke 失敗代表這次發布異常；網站已切換，不會自動回滾，應手動核准發布上一版。

網站每天按臺灣日期檢查官方 snapshot，超過 14 天、缺少日期或在未來會警告；重新建置不會把舊資料冒充新資料。`coverage.json` 保留缺件數，未有內文只連食藥署仿單頁，不保證官方頁有仿單。

本機本輪未呼叫網路、commit、push、配置 environment 或發布。正式排程、reviewer 與 Pages 須由 Claude／使用者照上述步驟驗收。


## C-044 健保規定獨立更新

refresh 在九來源預檢後，用 Poppler 核對整份健保 PDF，並以 Word 條文及修改日期建立 `nhi/rules.json`。健保工具安裝、下載或驗證失敗時，留下 warning、步驟摘要及 `nhi/status.json`，保留既有 rules；首次沒有 rules 也照常同步仿單，不建立空規定。新版部署預檢與 release 同時傳入 `--nhi-rules state/nhi/rules.json`、`--nhi-status state/nhi/status.json`，後者明確失敗時可接受前者缺檔。先成功執行一次新版 refresh，才會有 status；不要把缺少狀態紀錄當作更新成功。

仿單自己的失敗、部分進度保存及是否可自動發布判定保持原樣。仿單成功而健保失敗的排程可發布更新的仿單，公開 `release.json` 保留健保失敗欄位；網站顯示舊版警告或「健保條文尚未取得」。綠色 job 不代表健保最新，主管判讀見 README。Word／PDF 只作暫存，不公開鏡像；JSON 欄位見 [data-api](data-api.md)。本輪未下載官方檔案或執行 Actions，正式流程仍需維護者在授權環境確認。


## C-045 固定檔案網址與章節維護

網站名稱為「健保給付與電子仿單查詢」。健保規定下載只讀 `tools/nhi/rules_source.json` 的 `rulesDocx`／`rulesPdf`，不 fetch `rulesPage`，後者只作公開官方連結。若健保署變更檔案網址，由維護者更新這兩欄，再沿既有版本與雜湊檢查；不以 browser UA 或 challenge 繞過方式處理。章號依品項檔選取，第一次出現優先，找不到回退父章並保留 matchedChapter；仍缺章則維持 C-044 的失敗 warning／沿用舊版，仿單獨立更新。

本機真實資料離線演練目前為 revise：545 章找到 544 章，缺 `7.1`，因實際章號與句點之間有 tab，不符合本輪要求的立即接點格式。沒有放寬或跳過，也沒有產生新 rules.json；協調者決定格式前，不得把這批宣稱為成功更新。
