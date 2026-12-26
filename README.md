# 健保給付與電子仿單查詢

獨立於 ChemoDrugStable 的臺灣藥品仿單查詢網站。依中英文藥名、成分、許可證、健保碼或 ATC 找到藥證，再在同一頁顯示健保給付規定與結構化仿單原文。現行核准範圍見 [查詢顯示版規格](docs/spec-lookup.html)；原全文搜尋及 Pagefind 已移除。

本網站不是食藥署官方網站。查到某張藥證不代表因果、適用、禁用、藥品可互換或符合健保給付。資料只使用可追溯的官方來源，不收集、處理或儲存病人資料。

## Word 版本自動比對

每日台灣時間 10:23 的資料作業驗證健保署 Word 和 PDF，手動也可用 Refresh TFDA data state 的 rules_only 模式。公告 RSS 不參與此流程。正式發布仍須通過既有檢查。手動刷新資料後要另行發布。若來源更換網址，先核對 tools/nhi/rules_source.json。

在「健保給付異動」選取版本，比較該版和前一次成功保存的版本，或下載文字檔。首次留存作為基準。比較以 Word 的段落文字為限，合併連續空白，不涵蓋圖檔、字型或表格幾何。通則及附表另列，章號搬移可能呈現為移除及新增。藥品搜尋可查看對應章號與上下層差異，也能切至全部。章節相符僅供核對。

自 C-061 起，條文版本採 Word 與 PDF 頁首一致的更新日。檔案修改日另行記錄，兩份文件可以在更新日前製作。公告與生效時間缺乏依據時分欄顯示待核對，不從版本、章號或下載日推定。人工核對的公告與附件仍獨立顯示。

## 公告核對及更新

開啟 `?tab=changes` 查看全部已收錄公告。藥品查詢後使用 `&tab=changes` 依相同給付章號比對，仍可切回全部。章號可能涵蓋其他藥品或多項適應症，不能判定個別品項受影響。無相符紀錄時仍須查看[健保署公告](https://www.nhi.gov.tw/ch/lp-3258-1.html)。

每日完整規定由獨立工作流程檢查 Word 和 PDF。公告清單與 RSS 可能無法讀取，目前採人工核對後隨程式發布。先核對公告頁刊登日期、發文日、文號、修訂主題、章號及附件，檢查後續更正。僅維護公開欄位於 `config/nhi-notices.json`，絕不可加入院內品項。附件以十位文號數字及 .pdf 命名，存於專案外。核對雜湊，在具 pdfplumber（本次用 0.11.9）的環境執行以下命令，替換附件路徑與實際核對日。

```sh
python3 tools/nhi/prepare_revisions.py config/nhi-notices.json /path/to/pdfs --reviewed YYYY-MM-DD > /tmp/nhi-candidate.json
```

人工逐份比對候選檔及附件。確認標題生效日、兩欄次序、頁碼、跨頁章節、略文與數值後才替換 `web/nhi-revisions.json`。只處理單一生效日的雙欄對照表，格式不符或日期不明應保留原檔並另行核對。文字底色由程式比對，不代表官方畫線或實際給付條件。重新測試並依正式發布程序上線。

## 網站使用

- 沿用原健保頁的深色頁首、黃色核對提醒、搜尋框與統計小標籤。結果上方有「健保給付（N章）」、「仿單（N張）」與「健保給付異動」三個分頁，預設顯示健保章節卡；點選仿單分頁切到藥證卡，不重載也不跳到頁面下方。方向鍵、Home／End 可切換分頁，Tab 只停在目前選中的分頁。
- 輸入 2 到 100 個字元，按 Enter 或點「查詢」可在同一頁連查，保留已選分頁。中文輸入法組字時的 Enter 留給選字。
- 查詢不分大小寫與全半形。精確藥證／健保碼優先，其次為藥名前綴、欄位含有原詞，以及略去空格和連字號的藥名或成分片段。保留數字間的分隔符號，不對代碼做模糊修正，不搜尋仿單或條文內文。
- 找不到時，英文單字（5 至 40 字母）可建議增減一個字母、替換一個字母或相鄰對調的拼法。中文（3 至 12 字）可建議差一字或相鄰對調的同長片段。最多五項，先比前兩字，再按目錄出現次數排序。點選後才查詢，拼字相近不代表藥品相同或可替換。
- `?q=<文字>` 自動搜尋；`?license=<許可證字號>` 只顯示該藥證及其健保章節，優先於同時出現的 q。`&tab=label` 可分享／重載仿單分頁，`&tab=nhi` 為健保；不指定時預設健保。分頁切換也寫入網址。搜尋、藥證卡與品項內連結支援上一頁／下一頁，也可留在 OE iframe 內。
- 從所有命中藥證的健保碼取得章節，每章只顯示一張卡；「查看對應健保品項（N）」展開後列出本次對應健保碼及藥證。「健保給付條文（章號）」依大項、子項、細項縮排並放入可捲動區，仍逐字保留原文與換行。未列章節、缺章與資料讀取失敗都明示，不當作無限制。
- 章節卡提供原始官方章節 PDF 與健保署即時品項查詢；來源未提供章節 URL 時只連規定頁，不捏造 PDF。此為健保規定來源，不是 TFDA 仿單 PDF 備援。
- 仿單分頁的每張藥證卡列中英文名、藥證、成分、健保碼、ATC 與「官方仿單入口」，每批 50 張，可載入更多。有結構化原文者提供收合的「仿單全文」；**只有展開時才載入該內容 JSON**，保留章節目錄、捷徑、全部展開／收合及原文分段。再次收合／展開不重抓，失敗可收合後重試。無結構化仿單者不提供全文展開，只保留官方入口，不保證官方頁有仿單。
- 每張藥證卡另顯示「TFDA 核准適應症」，來源為九來源驗證快照 `licenses.raw` 的 **`適應症`** 欄位。預設最多兩行，按「…展開」查看完整原文，按「收合」恢復；保留空白、換行與標點，不從仿單或其他欄位推測。未提供時顯示「來源未提供」。藥證劑型仍未另行發布。
- 保留資料日期、涵蓋數、超過 14 天警告、健保更新失敗／尚未取得提示、免責與官方署名。摘要寫「本次對應健保碼」，因現有對照包含歷史列，沒有健保有效日期篩選，不能宣稱是「符合健保日期條件」或符合給付。

已移除事前審查清單、勾選、標籤及句子醒目標示。官方原文若含相關文字仍逐字保留，不刪改條文。`chemodrugstable-query` 與 OE 未修改，未重新加入舊頁的全文搜尋入口。

## 靜態資料與容量

- GitHub Pages 提供公開網站；GitHub Actions 驗證官方 snapshot、更新仿單、建立不可變候選版。
- `data/catalog.json` 是 schema 2 的精簡索引：欄位名稱只記一次，每列只含藥證、中英文名、成分名稱、健保碼、ATC、可選的仿單路徑、核准適應症或其預覽／分檔路徑。沒有重複 metadata、健保價格／歷史事件或仿單全文。
- `data/nhi/index.json` 保存健保碼 → 章節與原始官方連結；`data/nhi/rules.json` 保存所需條文及版本。結果頁最多額外讀取這兩個檔案，全文不進 `catalog.json`。
- `data/documents/*.json` 只為有結構化原文的藥證產生，包含藥證、版本、日期、官方入口與章節原文；不重複儲存 `search_text`。
- 查詢索引上限仍是 **10,000,000 bytes**。適應症加入後若超過，建置會先把較長原文移到 `data/indications/<id>.json`，索引保留原文前 80 個字元與路徑；只有展開該適應症時讀取分檔。若索引仍過大則建置失敗、保留上一版，不放寬關卡。所有適應症均逐字保留。
- 本機已驗證快照 `authorized-20260916-01` 的 22,494 張有效藥證，加入適應症後 catalog 實測 **6,455,636 bytes**，低於上限；22,493 張有文字，1 張來源未提供，本批適應症分檔 0 個／0 bytes。這是既有 2026-09-16 快照的離線重建，不表示官方資料已更新到今天。
- 公開網站超過 **900,000,000 bytes（900 MB）** 時 release 與 publication preflight 都停止，不切換上一版。`release.json`、release manifest、preflight 及核准摘要均有網站、索引與平均每份仿單容量。
- 既有 7 份真實仿單平均約 6.27 KB（加入適應症前的歷史網站容量約 3.89 MB）；用此小樣本推估 22,494 份約 145 MB。這不是全量容量或醫療涵蓋率保證，正式發布以實際 byte 數為準。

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

`rulesPage` 只供頁面連到健保署，不參與程式下載。協調者已回報該網頁受 Cloudflare challenge 保護；程式不嘗試繞過。**健保署變更 Word／PDF 檔案網址時，維護者須更新 `tools/nhi/rules_source.json` 的 `rulesDocx`／`rulesPdf`**。版本倒退與未知同版雜湊異動仍會失敗。若官方同版修訂，先取得兩份官方檔、驗證歷史完整原文指紋、比較全部區段（含通則與附表）及生效日，再經核對把舊／新 Word、PDF、全文 SHA-256 與差異章號列入 `sameVersionReviews`。只接受完全符合的指定修訂；新的未知差異停止。經核對的同版修訂保留舊 data-state Git 提交，現行日期索引及規則一次更新，規則 meta 保存核對紀錄。不能為了恢復日更而略過驗證。

章號以既有品項檔 `benefit_chapter` 為準；Word 章號與 `.` 之間允許空白／tab，避免把劑量與年齡當成章節。重複章號採第一次；找不到時回退父章，保留 `matchedChapter` 並在畫面說明。仍找不到則失敗，保留舊版。

協調者前輪已核對本機真實規定為 545／545 章（6 章回退父章），並允許 7.1 的空白／tab 格式；本輪只重做前端，未修改這個資料決定，也沒有重抓官方資料。靜態 JSON 欄位見 [data-api](docs/data-api.md)，移植出處見 [nhi-port](docs/nhi-port.md)。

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

瀏覽器測試只允許本機請求，涵蓋舊頁樣式、章節去重、原文縮排、品項折疊、展開才抓仿單、兩種深連結與分頁網址、ARIA 分頁／方向鍵／Home／End、適應症兩行展開／分檔按需載入、目錄與鍵盤操作、上一頁、手機寬度、免責／過期／更新失敗及錯誤顯示。若環境禁止啟動本機伺服器，應明列 Chromium 未執行，不以單元測試代替。

## 發布與隱私

每天臺灣 10:23 檢查健保署完整 Word 及 PDF。週一同時更新 TFDA 仿單，每輪最多追補 8 天。其餘六天沿用完整且未過期的資料，不查詢仿單 API。排程可能延後。檔案版本日期不代表個別條文生效日。`SUPERVISOR_APPROVAL_CONFIGURED=true` 與 `PUBLICATION_AUTHORIZED=true` 才能發布；首次、手動及程式 SHA 改變走 `github-pages` 人工 reviewer，同一最後核准 app SHA 的成功排程更新才可走 `github-pages-auto`。部署 smoke 現在實際驗證 `q` 與 `license` 兩種入口、完整 SHA、涵蓋數量及手機寬度。

公開排程限官方資料。完整健保碼優先查資料日有效品項、條文及唯一藥證，未對應藥證時保留健保品項資訊。院內來源與對照表由私人流程管理，公開排程不讀取院內清單、金鑰或對照，也不回寫私人資料。查詢連結僅帶公開健保碼，例如 `?q=健保碼`。

目前停點與限制見 [PROGRESS.md](PROGRESS.md)，決策及實際驗證見 [開發紀錄](docs/develog.md)。官方來源、公開授權及資料分支規則見 [official-sources](docs/official-sources.md)、[publication-rights](docs/publication-rights.md)、[data-state-branch](docs/data-state-branch.md)。
