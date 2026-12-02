# 藥品仿單與健保給付查詢

獨立於 ChemoDrugStable 的臺灣藥品仿單查詢網站。依中英文藥名、成分、許可證、健保碼或 ATC 找到藥證，再在同一頁顯示健保給付規定與結構化仿單原文。現行核准範圍見 [查詢顯示版規格](docs/spec-lookup.html)；原全文搜尋及 Pagefind 已移除。

本網站不是食藥署官方網站。查到某張藥證不代表因果、適用、禁用、藥品可互換或符合健保給付。資料只使用可追溯的官方來源，不收集、處理或儲存病人資料。

## 網站使用

- 一個查詢框，至少 2、最多 100 個字元。不分英文大小寫與全半形；空白是藥名文字的一部分。
- `?q=<文字>` 保留 OE 入口。精確藥證／健保碼優先，其次藥名前綴，再來是欄位包含文字；不搜尋仿單內文、不展開同義詞。
- `?license=<許可證字號>` 直接開啟該藥證。`q` 只找到一張藥證時也直接開啟；清單與仿單切換支援瀏覽器上一頁／下一頁。
- 清單包含中英文品名、藥證、成分、健保碼、ATC 與有／無結構化仿單標籤，每次顯示 50 張。
- 藥品頁在寬螢幕左右並排「健保給付規定」與「仿單」，手機上下排列。列出所有已連結健保碼、給付章節（條文去重）、Word 章節原文、規定版本與官方入口；未列章節明示「健保品項檔未列給付規定章節」。無結構化仿單仍有健保區塊及食藥署入口，不保證官方頁有仿單。
- 「事前審查條件清單」依健保條文原有編號提供勾選：`1.`、`(1)`、`（1）`、`①`、`一、` 等須位於段落／句子邊界。每項直接切取原文字串，不改寫；`1.1`、`第3.2節` 或小數劑量不當成清單編號，無編號則保留整段。
- 含「事前審查」或「事前審核」的完整原句會標示，章節標頭另列「需事前審查」及該原句。標籤只表示原文提到這些字，仍須讀原句的限制、例外與條件。勾選只存在當前頁面的記憶體，不使用任何儲存或傳送；重新整理／切換藥品清除。畫面明示「勾選僅供核對、不儲存、不代表符合給付」。
- 查詢按鈕為「查詢」。桌機頁首、免責與涵蓋資訊採精簡間距，搜尋框與按鈕並排；過期警告仍完整可見。保留頁首涵蓋率、實際資料日期、超過 14 天警告、免責及官方資料與授權署名。公開網站不產生 PDF 或檔案備援。

`chemodrugstable-query` 與 OE 未修改。「健保給付」改跳到同頁區塊，不再依賴外站的大型 HTML。顯示健保碼與條文不代表符合給付，仍須核對現行官方規定。

## 靜態資料與容量

- GitHub Pages 提供公開網站；GitHub Actions 驗證官方 snapshot、更新仿單、建立不可變候選版。
- `data/catalog.json` 是 schema 2 的精簡索引：欄位名稱只記一次，每列只含藥證、中英文名、成分名稱、健保碼、ATC、可選的仿單路徑。沒有重複 metadata、健保價格／歷史事件或仿單全文。
- `data/nhi/index.json` 保存健保碼 → 章節與原始官方連結；`data/nhi/rules.json` 保存所需條文及版本。藥品頁最多額外讀取這兩個檔案，全文不進 `catalog.json`。
- `data/documents/*.json` 只為有結構化原文的藥證產生，包含藥證、版本、日期、官方入口與章節原文；不重複儲存 `search_text`。
- 查詢索引超過 **10,000,000 bytes** 時建置失敗，須先分片；目前既有 22,494 張藥證離線重建約 3.83 MB，無須分片。
- 公開網站超過 **900,000,000 bytes（900 MB）** 時 release 與 publication preflight 都停止，不切換上一版。`release.json`、release manifest、preflight 及核准摘要均有網站、索引與平均每份仿單容量。
- 目前 7 份既有真實仿單平均約 6.27 KB，網站約 3.89 MB；用此小樣本推估 22,494 份約 145 MB。這不是全量容量或醫療涵蓋率保證，正式發布以實際 byte 數為準。

九來源 raw、SHA、網址、筆數、downloaded 分片與藥證對應、涵蓋率及 14 天新鮮度檢查保留。安全事件與健保詳細資料仍經資料流程驗證，但本版公開查詢只呈現規格要求的基本欄位。舊的人工同義詞審查檔仍保留稽核，不參與查詢。

## 日期回補與每週更新

手動 refresh 新增 `fetch_mode=per_license | date_backfill`。`date_backfill` 首次指定 `backfill_start_date=YYYY-MM-DD`，每次只查一天（startdate=enddate），每輪最多 **1、30、100、300 或 600** 天，請求間隔 2 秒。依使用者提供的 GetDrugDoc 實測改為逐日；本輪未重查官方 API，最早可用起始日仍待確認。

回補用 `structured/backfill-state.json` 記錄起始日、首次執行時的上一個臺灣完整日、下一個日期與完成狀態。終點固定，避免續跑時目標不斷後移；續跑起始日留白或沿用原日。每窗記錄回傳文件數、bytes 與秒數；日期 read timeout 240 秒（逐張 45 秒），逾時／5xx／HTML 錯誤頁或 aspxerrorpath 轉址最多再試兩次，退避 2／4 秒；仍失敗就停在當日，不拆窗。所有請求含重試維持 2 秒間隔。依既有 `newest_document` 留下最新版本；未完成前不把沒看到的有效藥證提早標為無文件。完成後，沒有已知下載文件的有效藥證設為 `no_document`，建立／銜接 `updates-state.json`，後續從該日期做逐日增量（排程每週一輪，最多追補 8 天）。已知較新仿單不會被舊窗覆蓋。

排程遇到回補已完成時只跑增量；尚未完成時維持原逐張／增量行為。手動 `per_license` 保留作備案。日期回補不讀取院內清單、不做院內優先排序。單窗仍受 64 MiB 回應限制，超限明確失敗、不跳窗。後續日期窗失敗時，前面完整成功的窗經進度證據及原有完整性檢查後仍原子保存到 data-state；游標停在失敗子窗起日，整輪 exit 1，未解決錯誤仍阻止發布。可選 backfill_skip_to_date 只接受手動未完成回補向前跳日，狀態與 log 留下略過紀錄，留白不跳過。

授權鎖不變：`TFDA_API_CALLS_AUTHORIZED=true`；手動必須勾 `authorization_ack`，日期回補與增量還要勾 `incremental_authorization_ack`；排程另需 `TFDA_SCHEDULE_AUTHORIZED=true`。完整操作見 [部署手冊](docs/deployment.md)。

## 主管如何確認每週更新

每週更新沿用既有排程與授權鎖。九來源快照驗證後，直接下載 `tools/nhi/rules_source.json` 設定的固定官方 `rulesDocx`／`rulesPdf`：Word 是條文及版本主來源，PDF 檔案完整性、頁首與檔案日期交叉核對。解析章節並核對品項檔所列章節，不再下載另一份健保品項或 TFDA 清單，不產生 39 MB HTML。runner 需 Poppler（workflow 已安裝）。

`data-state` 的 `nhi/rules.json` 只在下載、版本、文字量與章節驗證全部成功後原子替換。健保下載或驗證失敗時，保留最後成功的原檔，另外把本輪失敗寫入 `nhi/status.json`；仿單同步、完整性檢查及發布照常執行，仿單自己的失敗規則不變。初次尚無舊版時，不產生空條文檔，仍可發布仿單，健保區顯示「健保條文尚未取得」。保留的舊規定若缺少新章節，會明示缺章，不用空文字補上。

到 GitHub Actions 查看 **Refresh TFDA data state**：健保失敗會有 `::warning::` 註記及步驟摘要中的具體原因；**整輪綠色不代表健保也更新成功**，可能是仿單成功、健保沿用舊版。公開 `data/release.json` 與 `data/nhi/index.json` 都有 `nhi_rules_status`（`ready`／`failed`）、`nhi_rules_last_error`、`nhi_rules_last_checked_at`。舊資料未記錄檢查結果時為 `unknown`，離線未提供任何規定或狀態時為 `unavailable`，都不冒充最近更新成功。再次成功更新後會清除舊錯誤。

健保區會醒目顯示「健保條文最近一次更新失敗，目前顯示 X 版本（日期）」、失敗原因與最近檢查時間；沒有舊版則顯示「健保條文尚未取得」。`nhi_rules_version_date` 是目前顯示的條文版本日期，`nhi_rules.retrieved_at` 是該版本最近成功擷取時間；`nhi_rules_last_checked_at` 才是最近一次嘗試時間。官方版本可以長期不變，不要用建置日期或單一版本日期判斷是否更新成功。

`rulesPage` 只供頁面連到健保署，不參與程式下載。協調者已回報該網頁受 Cloudflare challenge 保護；程式不嘗試繞過。**健保署變更 Word／PDF 檔案網址時，維護者須更新 `tools/nhi/rules_source.json` 的 `rulesDocx`／`rulesPdf`**。同版雜湊變動與版本倒退仍會失敗，不能為了恢復日更而略過驗證。

章號以既有品項檔 `benefit_chapter` 為準；Word 章號後須立即接 `.`，避免把劑量與年齡當成章節。重複章號採第一次；找不到時回退父章，保留 `matchedChapter` 並在畫面說明。仍找不到則失敗，保留舊版。

本輪以協調者提供的 `output/nhi-real/` 本機 Word／PDF／品項檔完成無網路的更新嘗試：545 個品項章號找到 544 個，仍缺 `7.1`（原文為 `7.1\t.消化性潰瘍用藥：`，章號與句點之間有 tab）。依本輪要求未放寬此格式，更新失敗且未產生新的 rules.json，須由協調者決定後續規則。靜態 JSON 欄位見 [data-api](docs/data-api.md)，移植出處見 [nhi-port](docs/nhi-port.md)。

## 本機離線驗證

需求：Python 3、Node.js 20 以上；已安裝的 Playwright 套件及 Chromium。首次安裝依賴／瀏覽器需要另外允許網路，本輪不執行。

```sh
python3 -m unittest discover -s tests -p 'test_*.py'
node --test tests/*.test.mjs
node scripts/build-lookup.mjs \
  --input tests/fixtures/lookup-sample.json \
  --input tests/fixtures/structured-real-sample.json \
  --nhi-rules tests/fixtures/nhi/rules.json \
  --output site
node scripts/prepare-e2e.mjs
node node_modules/@playwright/test/cli.js test
```

瀏覽器測試只允許本機請求，涵蓋兩種深連結、原文、上一頁、手機寬度與錯誤顯示。若環境禁止啟動本機伺服器，應明列 Chromium 未執行，不以單元測試代替。

## 發布與隱私

每週一臺灣 10:23（cron `23 2 * * 1`，每輪最多追補 8 天仿單增量）排程授權與同版自動發布政策保留。`SUPERVISOR_APPROVAL_CONFIGURED=true` 與 `PUBLICATION_AUTHORIZED=true` 才能發布；首次、手動及程式 SHA 改變走 `github-pages` 人工 reviewer，同一最後核准 app SHA 的成功排程更新才可走 `github-pages-auto`。部署 smoke 現在實際驗證 `q` 與 `license` 兩種入口、完整 SHA、涵蓋數量及手機寬度。

可選 Secret `FORMULARY_CSV_URL` 只供逐張模式在記憶體排順序；網址、CSV、院內明細不得寫入資料、附件、release 或 log，只記合計。日期回補不使用它。不收集病人資料。更新失敗保留上一個已驗證版本；本機修改不代表已授權推送、部署或 API 實測。

目前停點與限制見 [PROGRESS.md](PROGRESS.md)，決策及實際驗證見 [開發紀錄](docs/develog.md)。官方來源、公開授權及資料分支規則見 [official-sources](docs/official-sources.md)、[publication-rights](docs/publication-rights.md)、[data-state-branch](docs/data-state-branch.md)。
