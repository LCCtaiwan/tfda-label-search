# 進度

## C-065（2026-12-31）

HIS2 下游因上游同版 Word／PDF 驗證失敗而停止比對。完成兩檔下載、當前 549 章／649 全文區段差異比對與歷史雙次重跑，本機歷史驗證通過。待正式 rules_only、HIS2 compare/apply 與公開資料實查。

## C-064 （2026-12-29）

Air 分支 air/tfda-label-links 已完成 TFDA 外連與原查詢網址驗證。發布依原有 Pages 審核及線上檢查流程。固定檔案連結不會隨每日資料更新，後續換版需依藥證頁重新核對。

## C-063（2026-12-29）

六個完整代碼的補查與原給付索引隔離。新版程式搭配 12/28 正式資料已逐筆展開仿單。發布後以原本的 `?q=代碼&tab=label` 複驗六筆，並確認 KC00760209 仍顯示 5.1。若日後健保索引納入同碼，優先採官方紀錄。

## C-062（2026-12-26）

同版修訂 9.20 第 2(3) 款已完成真實原檔及歷史版本的本機雙次驗收：548 章、6 個父章、649 全文章節／通則／附表區段；只插入「、116/1/1」，其他原文不變。待正式 rules_only 排程及 HIS2 compare/apply 驗收，不能以本機成功表示正式資料已更新。


## C-061（2026-12-23）

本機以正式 12/01 基準及 12/23 健保署原檔驗證，548 章完整，跨版文字比對列出 11 個修改章號。發布後以 data/release.json 的 ready、2026-12-23 和 data/nhi/word-history.json 的兩版紀錄驗收。往後排程沿用相同檢查。

## C-060（2026-12-18）

Word 全文留存、版本差異與分頁已完成本機測試。正式基準由 rules_only 流程建立，依發布紀錄及 data/nhi/word-history.json 核對。首次只有一版，不回推歷史。仍須等健保署發布第二版才能驗證真實跨版。

## C-059（2026-12-18）

給付異動分頁及台灣時間顯示已通過本機驗收。發布依原站 Pages 流程，以線上 release.json 及 Actions 核對。收錄 5 份已核對的公告、8 章，公告清單與 RSS 曾回 403。新增公告仍需人工查核。

## C-058（2026-12-18）

MacBook Air，air/daily-nhi-rules，基於已發布的 C-057。每日健保、每週仿單已完成本機驗證。合併後新程式 SHA 仍須依現行流程核准發布，再核對排程執行與線上版本。

## C-057（2026-12-18）

MacBook Air，`air/search-enter`，基於 C-056。已在本機驗證 Enter 連查、藥名及成分的模糊搜尋與無電子仿單時的官方入口。尚未合併、推送或發布。待核准後再更新主線及正式站。

## C-056（2026-12-18）

MacBook Air，`air/nested-label-tables`。C-055 已由 Pages 執行 50226738244 發布。C-056 在相同仿單資料上修復 70 張藥證的 72 節。依授權通過測試後合併主線及重建全站。上線狀態以 Pages 執行結果、正式站 release.json 與逐節驗證紀錄為準。

## C-055（2026-12-18）

MacBook Air，`air/label-paragraphs`。全站結構化仿單在建站時還原原文段落、標題、清單及表格，適應症展開時套用編號縮排。已以資料分支 9923cf2 的公開仿單在本機比對。尚未合併、推送或部署。正式套用時須用新版建站流程重新產生全站文件，無須重新向 TFDA 下載。

## C-054（2026-12-18）

MacBook Air，air/short-notice。使用者授權測試後合併至主線並發布至原網址。只更新查詢頁文字與對應檢查，不變更查詢參數、院內清單、排程或 OE 擴充功能。

## C-053（2026-12-18）

MacBook Air，air/public-data-only。已獲准合併主線及更新排程。保留既有官方資料排程和 Pages 核准政策。新版本的線上狀態以發布工作與實際頁面為準。

## 目前停點：C-052（2026-12-05，新批價碼先查院內查詢頁）

- 機器 air；使用者指定的 `air/hospital-lookup`，開工 HEAD `df314eb`。保留原有未追蹤任務書；依要求不 commit、不 push、不部署。
- 新批價碼才以 Secret 指定的 WebForms 查詢一次；有效藥證還須核對品名，失敗／不符回原三步比對並保留登載註記；專案進口且仍待確認者標無藥證。既有列不變。
- 工具檢查 pass：Python 全套 197 項；refresh YAML 解析及 22 段 `bash -n` 通過，workflow 僅增加一行 Secret env。完整證據見 `docs/develog.md` C-052。
- 未驗證：真實院內查詢、正式 Secret 與 GitHub Actions；本輪只用合成資料。`git fetch origin` 因 worktree 外共用 Git 目錄不可寫而失敗，未確認最新遠端。
- 下一步：由 Claude 審閱本輪未提交差異；在另行授權的正式環境驗證 Secret／查詢接線，再依使用者安排提交。

## 以下為 C-051 以前的歷史停點

## 目前停點：C-051（2026-12-04，院內品項仿單覆蓋）

- 機器 air；分支 `air/formulary-coverage`，開工 HEAD `6a2105f`，工作目錄乾淨。接續指定的 2026-12-04 規格與任務書；變更編號接 CHANGELOG 的 C-050。
- 已完成對照 CSV、三步自動比對、覆蓋分類與 Markdown／JSON CLI、逐張藥證優先清單及 refresh 接線。既有列保留、停用品項不計覆蓋，所有新增測試僅使用合成資料。
- 私人資料僅存 runner 暫存區；私人提交在 data-state 成功提交後執行，失敗使 job 失敗，金鑰與資料在結束時清除。因 actions/checkout 的路徑限制，私人 clone 改用 Git／SSH，原因與驗證見 docs/develog.md。
- 驗收修正：只有對照更新步驟使用 `continue-on-error: true`；失敗時不設定優先清單、不執行 coverage／私人 push，仿單與公開 data-state 仍照常更新，提交之後才以指定通用訊息報錯。本輪依要求不 commit、fetch 或對外 push。
- 工具檢查 pass：驗收修正後 Python 全套 181／181（28.783s），含更新失敗仍完成公開提交的合成案例；本輪 YAML 解析、22 段 bash 語法及差異空白檢查通過。前輪 Node 排除缺少 Playwright 的 deployed-smoke 後 27／27，本輪未重跑 Node。
- 未連接院內 Sheet／私人 repo、未觸發正式 Actions 或 issue 通知；未對外 push、部署或呼叫 TFDA API。本機 Git 共用目錄位於可寫範圍外，fetch 與 `git add` 均被沙箱拒絕（FETCH_HEAD／index.lock：Operation not permitted），因此尚未建立 commit。
- 下一步：在可寫共用 Git 目錄的環境完成本機 commit；正式 Secret、私人 repo 與通知流程仍需由維護者於另行授權的 Actions 執行中驗證。

## 以下為 C-047 以前的歷史停點

## 目前停點：C-047（2026-12-02，結果分頁與核准適應症）

- 機器 air；接續使用者指定 `air/classic-layout`，未操作 `.git`、main、網路、提交、推送或部署。開工檔案雜湊與副本在 `/tmp/tfda-c047-before`，保留 C-046 既有變更。
- 兩分頁原地切換，預設健保，`tab=label` 可重載／分享，q／license、歷史紀錄與仿單目錄捷徑保留；ARIA 與鍵盤已實作。
- 適應症直接取九來源驗證快照的 `適應症` 欄，不改原文；兩行收合、缺值提示，catalog 超過 10 MB 時自動移出必要長文到按需分檔。查詢規則及資料完整性關卡不變。
- 工具檢查 pass：Python 160／160、Node 30／30、README fixture build、prepare-e2e、5 個 JS 語法檢查，22 項 E2E 可載入。實際快照量測：22,494 張藥證 catalog 6,455,636 bytes，適應症分檔 0 個／0 bytes。
- 工具檢查受阻：Playwright webServer 的 socket.bind 得 PermissionError，Chromium 未啟動。畫面、實際鍵盤／分頁／手機操作與使用者驗收仍為未驗證。
- 下一步：允許啟動本機 server 的環境重跑 README Playwright 22 項，再由使用者驗收桌機與手機兩分頁、適應症兩行展開。通過後由 Claude 審查差異與提交。本機容量輸出在 `output/indications-c047/`（忽略，不提交官方原檔）。

## 以下為 C-046 以前的歷史停點

## 目前停點：C-046（2026-12-02，恢復原健保頁版型）

- 機器 air；依使用者提供已切到 `air/classic-layout`，基於 main `467fa12`。未讀寫 `.git`、main、推送、部署或連網；開工副本 `/tmp/tfda-classic-before` 保留原有工作。
- 已依 output/classic-ref/template.html 與兩張截圖重用舊 CSS／卡片結構：深色頁首、黃色提醒、搜尋、統計、去重健保章節卡與下方藥證卡。名稱「健保給付與電子仿單查詢」，q／license 比對規則不變。
- 條文保留原文、換行與條款縮排；展開對應品項才填入代碼／藥證，展開仿單全文才抓文件，保留目錄、全部展開收合與捷徑。移除事前審查 UI 模組／測試／fixture。公開 JSON 無獨立 TFDA 核准適應症與藥證劑型欄位，因此不顯示；沒有日期篩選，不以符合日期條件宣稱對照數。
- 工具檢查 pass：Python 158／158、Node 28／28、README fixture build、prepare-e2e、4 個 JS 語法檢查。18 項重寫 E2E 可列出；實跑因 127.0.0.1:4173 socket.bind PermissionError 而未啟動 Chromium。功能單元通過，視覺／操作為未驗證，不能宣稱已與截圖驗收一致。
- 下一步：協調者在允許本機 server 的環境重跑 README 五個命令與 18 項 Chromium，依兩張舊頁截圖比較寬／窄版；確認章節去重、條款縮排、展開才抓仿單、深連結與警告後，再由使用者驗收及 Claude 提交。本輪不動資料更新／7.1 規則與每週排程。

## 以下為 C-045 以前的歷史停點

## 目前停點：C-045（2026-12-02，固定健保網址、章節與頁首調整）

- 機器 air；分支／HEAD 依使用者提供 `air/nhi-merge`／`a4aba00`。未讀寫 `.git`、連網、呼叫 TFDA API、推送或部署。接續 C-044，既有獨立失敗狀態與仿單更新流程不變。
- A 完成程式修改：直接用 rules_source.json 的固定官方 Word／PDF URL，不下載 rulesPage；網頁只作官方入口，刪除不再使用的頁面尋找函式。版本倒退／同版雜湊變動檢查保留；官網換檔案網址需維護設定。
- B 判定 revise：章號要求立即接句點、排除劑量／年齡，依品項章號選取，重複取第一段，子章回退父章並保留 matchedChapter。以提供的本機真實檔案完成一次 update_rules 嘗試，545 個章號找到 544 個，6 個回退父章，仍缺 7.1。實際行為 `7.1\t.消化性潰瘍用藥：`，號碼與句點之間有 tab；沒有放寬或略過，更新失敗且沒有產生新 rules.json，大小不適用。
- C 程式完成：名稱「藥品仿單與健保給付查詢」、按鈕「查詢」；桌機縮小頁首、三個提示區與表單，免責全文、過期警告和涵蓋資訊保留。舊 E2E 只改按鈕選擇器，未刪檢查，另加桌機首屏測試。
- 工具檢查 pass：Python 157／157、Node 30／30、README fixture build、prepare-e2e、3 個 JS 語法檢查。25 項 Playwright 可列出；實跑受 sandbox socket.bind PermissionError 阻擋，Chromium 未啟動，未驗證畫面／使用者驗收。
- 7.1 決定：章號與句點之間允許空白／tab（`HEADING` 改為 `[ \t]*\.`），加回歸測試。真實離線重跑 update_rules：545／545 章全部找到（6 章回退父章），版本 115.12.1（2026-12-01），rules.json 1,114,219 bytes，226 章提及事前審查。Python 全部、Node 30、Playwright 25／25 本機通過；已核對桌機首屏截圖。尚未合併 main、未觸發正式排程。

## 以下為 C-044 以前的歷史停點

## 目前停點：C-044（2026-12-02，健保失敗不阻擋仿單更新）

- 機器 air，分支及 HEAD 依使用者提供 `air/nhi-merge`／`9b2e292`；未讀寫 `.git`、連網、提交、推送或部署。接續 C-043。
- 健保失敗後保留既有 `nhi/rules.json`，另存 `nhi/status.json`，以 warning／步驟摘要揭露；仿單步驟、失敗及 partial-progress／發布判定不變。
- data-state manifest、release 與前端 index 保存 `nhi_rules_status`、`nhi_rules_last_error`、`nhi_rules_last_checked_at`。有舊版顯示失敗警告及版本；首次無舊版則顯示「健保條文尚未取得」，仍有仿單，沒有空規定檔。
- 工具檢查 pass：Python 155／155、Node 29／29、README fixture build、prepare-e2e、4 個 JS 語法檢查、3 份 workflow YAML／37 個 bash run block。新增測試實際執行 workflow shell（官方下載／label API 用本地 stub），涵蓋有／無舊版、Poppler 安裝失敗及仿單失敗仍回失敗。
- Playwright 受阻：`socket.bind` 得 PermissionError，Chromium 未啟動。24 項可列出，不能視為畫面或操作通過。使用者驗收、正式 Actions 與官方檔案下載皆未驗證。
- 下一步：協調者在可開 server 的環境重跑 README 五個命令及新警告 E2E，再於授權環境驗證新版 refresh 將 status 保存到 data-state、仿單成功時仍能發布並顯示健保警告。

## 以下為 C-043 以前的歷史停點

## 目前停點：C-043（2026-12-02，條件清單與 ATC fixture 修正）

- 機器 air，依使用者指定沿用 `air/nhi-merge`，未讀寫 `.git`、提交、推送、部署或連網；接續 C-042。協調者回報前版 21 項 E2E 有 1 項失敗，此為外部提供的驗收結果。
- 精確根因：`ａ０１ａａ０１` 正規化為 `A01AA01`，被 E2E fixture 複製到第一及第四張藥證；其餘四個 q 只有第一張。已改為只設定必要的健保碼／章節，五個 q 的離線回歸全部單筆。沒有修改查詢邏輯或舊測試預期。
- 健保章節依原始編號切片成可勾選條件，無清單保留全文；事前審查／事前審核原句標示，章節標頭附標籤及原句。切片與標示均使用 source offsets／slice；勾選只在 DOM 記憶體，無任何儲存，重整清除。
- 工具檢查 pass：Python 149／149、Node 28／28、README fixture build、prepare-e2e；4 個 JS 語法檢查及 23 項 Playwright 列表成功。瀏覽器實跑受阻：`socket.bind` 的 PermissionError，Chromium 未啟動，不能宣稱新清單操作／手機／視覺通過。
- 下一步：協調者先重跑 README 五個命令，驗證原有 q 測試及新清單的勾選、重整、原句標籤、320px 無橫捲；其餘 C-042 正式健保來源與容量核對仍待授權環境進行。

## 以下為 C-042 以前的歷史停點

## 目前停點：C-042（2026-12-02，健保規定與仿單同頁）

- 機器 air，依使用者提供在已切好的 `air/nhi-merge` 工作；未讀寫 `.git`、未 commit／push／部署，未呼叫 TFDA API 或下載官方檔案。接續 C-041；不修改 `chemodrugstable-query`。
- 功能程式完成：健保整份 Word → 章節原文，以 PDF 核對日期及完整性；接入每日 refresh、data-state manifest 與 release。失敗保留舊版，正式 release 必須提供已驗證 `nhi/rules.json`。
- 公開新增 `data/nhi/index.json`（健保碼對照）及 `data/nhi/rules.json`（所需條文），全文不進 catalog；藥品頁並排兩區，窄版上下排列，無結構化仿單仍顯示健保區塊。多碼列出、章節去重、版本／擷取時間／官方連結及免責保留。
- 工具檢查 pass：README 的 Python 149／149、Node 23／23、fixture 網站建置及 prepare-e2e；3 份 workflow YAML／38 個 bash block、3 個 JS 語法檢查通過。21 項 E2E 可列出，不能視為執行通過。
- 工具檢查受阻：README 的 Playwright 執行 exit 1，webServer 綁定 `127.0.0.1:4173` 被沙箱拒絕 `PermissionError: [Errno 1] Operation not permitted`，Chromium 尚未啟動。手機橫捲、雙欄實際版面、console 與使用者驗收尚未驗證。沒有繞過限制。
- API 文件見 `docs/data-api.md`；來源與刪除的移植材料見 `docs/nhi-port.md`；僅列出、不刪除的交接清理候選見 `docs/handover-cleanup.md`。正式資料容量未知，小型 fixture 新增健保兩檔共 1,338 bytes。

### 下一步（C-042）

1. Claude 審查本輪未提交差異；在允許本機 server 的環境重跑 README 全部五個離線命令，尤其 21 項 Chromium，並人工驗收寬／窄版。
2. 獲授權後執行首次正式健保更新，核對官網「整份」連結、Word／PDF 日期、重複／缺漏章號及實際容量；格式不符時應修正 parser 與 fixtures，不能放寬成空資料成功。
3. 更新成功的 data-state 有 `nhi/rules.json` 後，再依既有發布流程建立候選版；本輪未執行外部更新、提交或部署。

## 以下為 C-041 以前的歷史停點

## 目前停點：C-041（2026-12-01，超量回應與回補續跑）

- 接續 C-039 失敗日處理與 C-040 XML 清理；機器 air，分支 `air/oversize-day`。回應上限提高到 256 MiB，三處超量檢查統一拋出 `ResponseTooLargeError`；日期回補遇超量只嘗試一次，記錄失敗日後沿既有流程繼續，未取得藥證留待逐張補齊。
- 工具檢查 pass：`PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests`，137／137（2.572 秒）；`git diff --check` 通過。測試涵蓋三處超量檢查與 2026-04-06 超量後接續 04-07 的離線案例。
- 未驗證：正式 TFDA／Actions 續跑及使用者驗收。`git fetch origin` 因沙箱無法寫入共用 Git 目錄受阻，未取得最新遠端；依使用者要求未 commit，亦未推送或部署。下一步由維護者審查差異後在授權環境重跑原回補。

## 以下為 C-036 以前的歷史停點

## 目前停點：C-036（2026-12-01，新版閱讀 smoke 與逐日更新）

- 接續 C-035 閱讀版及 C-034 XML checkpoint。機器 air；遵守本輪要求，未讀寫 `.git`、切分支、提交、推送或外連。原有 `web/*`、label-text 測試與其他既有修改完整保留，保持未提交。
- 目錄仍有真正的頁內連結；收合時角色查找看不到目錄，修正 E2E 與共用正式 smoke，先點「全部章節」、再點章節並核對展開及原文。沒有改動前端設計。
- 回補與增量一律 `startdate=enddate`，保留原游標與逐日 checkpoint；不再拆窗。HTML 錯誤頁／aspxerrorpath 轉址視為暫時伺服器錯誤，最多再試兩次、2／4 秒退避；失敗停在當日，保留經驗證的先前進度且不發布。64 MiB 硬上限保留，每日完成後釋放解析文件。
- 回補選項 1／30／100／300／600 天；增量每輪最多 3 天，排程固定最多追補 3 天；refresh timeout 330 分鐘。部分進度證據必須起訖同日，落後天數仍按未完成日數計算，14 天發布門檻保留。
- 工具檢查 pass：Python 120／120、Node 20／20；prepare:e2e、18 項測試載入、3 份 YAML／35 段 bash 語法通過。自己檢查：與開工副本比對，本輪未改 web 檔案。
- 未驗證：Playwright 實跑在 webServer bind 被沙箱拒絕（PermissionError），沒有進入瀏覽器；正式 TFDA／GitHub Actions／Pages 未連外測試；使用者視覺與操作驗收尚未進行。

### 下一步（C-036）

1. Claude 在允許本機 server 的環境執行 `npm run prepare:e2e && npx playwright test`，確認 18 項（含正式共用 smoke 的 q／license）及閱讀版畫面。
2. 審查未提交修改；另行授權後由維護者提交／部署 workflow，先用逐日小批核對 data-state 游標、HTML 錯誤重試與失敗進度保存。

## 以下為 C-035 以前的歷史停點

## 目前停點：C-034（2026-12-01，XML 宣告誤擋修正）

- 接續 C-033 與使用者提供的 Actions run 46462305512：2022-04-30..2022-05-09 回傳 88,886 bytes，115 秒後被全回應宣告掃描拒絕；未取得或連線重查該回應，內嵌 HTML 為待正式重跑確認的原因。
- Expat 在真正 DTD 開始處拒絕，不展開自訂實體；CDATA／跳脫欄位的 HTML 宣告保留。語法錯誤附 byte 位置及有界跳脫片段，整窗嚴格失敗及原有部分進度規則保留。
- 工具檢查 pass：Python 116／116、Node 16／16；自己檢查以開工副本比對本輪差異。使用者驗收／正式 Actions 重跑未驗證。
- 機器 air；依使用者要求未操作 `.git`、切分支、提交、推送或外連，修改保持未提交。下一步由維護者審查，另行授權後提交及重跑原日期窗。

## 以下為 C-033 以前的歷史停點

## 目前停點：C-033（2026-12-01，日期窗失敗保留進度）

- 機器 air；依本輪要求未讀寫 .git、查／切分支、commit、推送或呼叫外部網路。接續 C-032 及使用者提供的 Actions run 46457701161 結果。
- 日期回補與增量：後續窗失敗時，只有已完整寫入成功窗（或明確跳日）且失敗窗尚未寫入文件，才標示安全部分進度；workflow 核對本輪報告、游標及原有來源／文件／容量檢查後原子保存。整輪仍失敗，發布仍拒絕未解決錯誤。
- 日期 read timeout 240 秒、逐張 45 秒；最多再試兩次、2／4 秒退避、Retry-After 與 2 秒間隔。持續逾時拆成 5 日再 1 日；64 MiB 上限不變，log 加耗時。job 時限 120 分鐘；回補選項新增 400。
- backfill_skip_to_date 只允許手動未完成回補向前，且不超過固定終點；狀態、log、報告均保留略過紀錄。
- 工具檢查 pass：Python 111／111、Node 16／16；離線重現 157 個空窗後失敗，游標為 2022-04-30。細節見 docs/develog.md C-033。正式 TFDA／GitHub Actions 保存與 push 未驗證；使用者驗收尚未做。

### 下一步（C-033）

1. 審查未提交修改；獲授權後由維護者提交、更新 workflow，再正式續跑驗證。
2. 如明確決定略過已確認的空窗，手動填 backfill_skip_to_date=2022-04-30；不填就從原游標重查，本輪未修改真實 data-state。
3. 核對失敗 run 仍為失敗、data-state 已保留成功窗、下一輪從失敗子窗續跑；其餘 C-032 網站與 Chromium 驗收繼續保留。

## 以下為 C-032 以前的歷史停點

## 目前停點：C-032（2026-11-30，查詢顯示版第 1、2 階段）

- 機器 air；依使用者指定在 `air/lookup-view` 工作，未讀寫 `.git`、切分支、commit、推送、部署或呼叫外部網路／API。
- 已依 `docs/spec-lookup.html` 實作查詢顯示版：單框基本資料查詢、`q` 單筆直開、`license` 深連結、章節目錄與原文、版本日期、指定官方及健保連結、瀏覽器上一頁／下一頁。Pagefind、全文布林 UI／依賴／建置／測試移除；公開索引改精簡欄位，無原文者沒有個別內容檔。
- 日期回補可手動選 1／10／50／200 個十日窗、2 秒間隔、固定完整日終點、游標續跑、逐窗文件數與 bytes、64 MiB 明確拒絕。完成後銜接增量並標記未知藥證 no_document；排程只做增量，手動逐張仍可備案。保留授權、原子批次、完整性、自動發布及院內清單隱私規則。
- 容量發布關卡：索引 ≤ 10 MB、網站 ≤ 900 MB（十進位）；manifest／preflight／核准摘要都有實際容量。既有 22,494 張藥證離線建置索引 3,829,389 bytes、網站 3,892,403 bytes；7 份真實仿單平均 6,272 bytes，以此小樣本推估全量約 145 MB，不能當全量保證。
- 工具檢查：Python **99／99**、Node **16／16**、fixture release、本機既有資料重建、3 份 YAML／35 個 shell blocks、JS 語法均通過。完整證據在 `docs/develog.md` C-032。
- **Chromium 未驗證**：13 項測試已更新且可列出，執行時本機 server bind 被沙箱拒絕 `PermissionError: [Errno 1] Operation not permitted`，未進入瀏覽器；不能宣稱手機／console／視覺通過。Claude／使用者驗收尚未做。

### 下一步（C-032）

1. Claude 審查未提交差異，在允許本機 server 的環境執行 13 項 Chromium，確認操作與手機畫面，再由使用者驗收。
2. 另行授權後，在 GitHub Actions 用日期回補 **1 窗**量測官方可用起始日與實際 bytes；本輪沒有猜起始日或實測 API。
3. 依實測決定 10／50／200 窗並續跑，核對 data-state／release 容量和 14 天關卡，再依既有首次 reviewer 流程發布及正式 smoke。
4. 第 3 階段 ChemoDrugStable 反向串接仍未做，依規格須另行確認。

## 以下為 C-031 以前的歷史停點（舊全文設計不再代表現況）

## 目前停點：C-031（2026-11-30，Pages artifact 保留期限）

- Pages 候選 artifact 明確保留 7 天；部署手冊提醒須於期限內人工核准，逾期重跑 **Build and approve TFDA Pages**，workflow 回歸測試已補斷言。
- 工具檢查：離線 Python 85／85、Node 12／12、正式同義詞驗證通過。GitHub 核准與部署未驗證；未碰 `.git`、切分支、commit 或推送。

## 目前停點：C-030（2026-11-25，workflow 有效性修正）

- 在 `air/structured-only` 修正 refresh 的 job-level env 使用不允許的 `runner.temp`：第一步改用 runner 環境變數，將 `APP_COPY`、`SNAPSHOT_ROOT`、`SNAPSHOT_ID` 寫入 `GITHUB_ENV`，後續引用不變。
- 三份 workflow 已離線審查 context 位置與事件分支，deploy-pages／ci 無須修改。新增初始化實際執行與 job-level context 回歸測試。
- 工具檢查：Python 85／85、Node 12／12；三份 YAML 解析及 35 個 shell block 的 `bash -n` 通過。未安裝 actionlint，未做 GitHub 線上驗收；未連網、切分支、commit 或 push。下一步是在允許的環境重新執行 GitHub workflow，確認平台接受。

## 目前停點：C-029（2026-11-25，目標 9–12）

- 機器：air；分支：`air/structured-only`。保留使用者既有目標文件差異；未切分支、commit、push、部署或呼叫網路，由 Claude 審查及提交。
- 已實作每日臺灣 10:23 排程、5／500 張選項、雙 TFDA 授權鎖、snapshot 缺少／超過 14 天自動更新；手動授權與增量另行授權、2 秒間隔、Retry-After 及續傳保留。
- 可選 Secret `FORMULARY_CSV_URL` 只在記憶體排序院內優先（商品名 → 成分名 → 僅 ATC → 其他）；停用列忽略、同層穩定、只記合計，失敗照原順序。
- 正式發布取消 98% 下限，保留完整性與新鮮度檢查。依使用者本輪澄清：初次建庫未完成且尚無增量游標可先上線；已有游標仍須不超過 14 天，完成卻缺游標仍拒絕。網頁顯示逐步補齊數量、百分比與最後更新日；`coverage.json` 保留，空文字不灌水。
- 首次、程式 SHA 改變及手動發布走 `github-pages` reviewer；相同最後核准 app SHA 的成功排程資料更新才可走 `github-pages-auto`。人工部署及 smoke 成功後才寫入 `data-state/approved-app.json`；排程 artifact 固定 upstream run 與 app/data SHA。
- 操作文件已列出四個 repository variables、可選 secret、兩個 environment、本人核准與停機步驟。見 `docs/deployment.md`、`docs/supervisor-guide.md`。
- 工具檢查：Python 83／83、Node 12／12、三份 YAML／34 個 shell block、同義詞與差異檢查通過，證據見本輪 `docs/develog.md` C-029。尚無 GitHub、API、reviewer、正式 Pages 或 Chromium 視覺／互動驗收；本輪只使用 fixture、mock 與本機檔案。

## 目前狀態

- 專案名稱：「TFDA仿單搜尋」。
- 本地位置：`/Users/lcc/Desktop/PGY許願池/tfda-label-search`。
- `SPEC.md` 已由使用者確認。
- 已決定與 `chemodrugstable-query` 分開，既有線上網站與 Git 歷史保持不變。
- 已移植 TFDA 結構化仿單解析器、九個官方來源設定、來源驗證器及 15 個 Python 測試。
- 已建立 Pagefind 靜態索引產生器與查詢頁，支援中文／英文、AND、OR、NOT、章節原文及官方連結。
- 已建立不可變靜態 release：串接藥證、成分、健保碼、ATC、安全事件及食藥署仿單頁；候選版失敗不會切換 `active.json`。
- 已核對 TFDA 2025 年 9 月官方電子仿單交換格式，並建立九來源全成全敗 snapshot、逐藥證續傳與 10 日增量更新工具。
- 搜尋索引已改成每份仿單一筆候選記錄，命中後逐章精確比對；結果可每次載入 50 筆。
- 1,000 與 5,000 份合成容量試驗通過；加入精確藥品目錄後，5,000 份、250,000 章網站約 103 MB，36.14 秒建好，瀏覽器首次搜尋約 1.1 秒。
- CI 已加入 10 個 Chromium 端到端測試，涵蓋任意短詞、英文、AND／OR／NOT、測試專用 reviewed 同義詞、分批載入、完整藥證、網址深連結、輸入上限、去重、metadata-only 食藥署仿單頁、歷史官方事件、健保詳細資料、資料過期警告、可見署名與手機寬度。
- 已完成受授權的手動／排程資料更新與 Pages 發布 workflow：`data-state` 每批成功才 commit；發布預設上鎖，必須先設定主管 required reviewer。
- 結構化仿單依證別分片保存，避免單一資料夾累積過多檔案；429／暫時錯誤會遵守最長 60 秒的 `Retry-After`。
- 已完成完整離線發布演練、英文搜尋與頁尾資料版本／SHA-256 指紋；目前 76 個 Python／Node（64 Python + 12 Node）與 10 個 Chromium 測試通過。
- 5000 份手機資源量測：常見詞新增約 8.38 MiB JS heap、傳輸 4.33 MiB；完整藥證新增約 6.61 MiB、傳輸 3.62 MiB。
- `data-state` 只保留官方 raw、manifest、結構化仿單與人工部署核准紀錄；單檔超過 95 MiB 會在 commit 前停止，manifest 會留下總容量與最大檔案供稽核。
- 2026-09-16 已依授權下載九項正式官方資料；最大檔是 96,434,108 bytes 的健保資料，低於 95 MiB 保護線，但只剩約 3.0 MiB 空間。
- 已核對 TFDA、健保署與政府資料開放授權：正式網站只發布結構化仿單純文字，排除內嵌圖片、PDF 鏡像及機關標誌，並補齊提供機關與授權署名。
- `release_preflight.py` 會產生公開發布稽核報告，授權依據超過一年會要求重查；`TFDA_API_CALLS_AUTHORIZED` 與 `PUBLICATION_AUTHORIZED` 兩道變數鎖預設都不放行。
- 每個網站都有程式／資料完整 SHA 的 `release.json`；部署 workflow 可指定舊 SHA 走同一條主管核准流程回滾，完成後會用 Chromium 在正式網址核對版本並搜尋一張目錄內藥證。
- 正式資料 workflow 已接入初次建庫與 10 日窗增量協調器：最後一批初始資料先獨立 commit，下一輪從建庫開始日補更新；發布時已有增量游標不得落後超過 14 天；初次未完成可暫無游標，完成後必須補上。
- 正式發布會重新解析九個 raw 檔並核對 snapshot 的網址、SHA-256 與筆數；每張 downloaded 仿單也會核對分片路徑、藥證與狀態，無關 JSON 不可混入。
- 公開的資料日期使用 snapshot 實際擷取時間；部署 smoke 會核對本次核准的完整 app/data SHA，回滾時也使用該舊 app SHA 的檢查器。
- GitHub 官方 Actions 已依 2026-09-15 官方 release 查詢結果更新，並固定到完整 commit SHA。
- `npm audit --audit-level=high --package-lock-only` 回報 0 個已知漏洞。
- 資料 workflow 手動預設每次最多 25 張並要求本輪授權勾選，排程固定 500 張且另需排程授權；九個批次來源平常重用已驗證 snapshot，第一次或主動更新時才全部重抓。
- 沿用 snapshot 時會在結構化仿單 API 呼叫前先重驗九來源；不可信資料會在零次仿單請求時停止。
- metadata-only 結果只顯示指定 `im_detail_1/` 路徑的「食藥署仿單頁」；舊 PDF 備援連結已移除。
- 公開涵蓋摘要與 `data/coverage.json` 只計算有／無結構化仿單文字。
- 部署 smoke 會交叉核對核准 release、公開涵蓋報告及藥品目錄；本機完整演練已確認 114 份總數與涵蓋分類一致（C-028 起改為兩類）。
- 正式人工同義詞現在必須通過格式、字數、正規化重複、跨組衝突、審查人與日期驗證；未審查草稿不會公開，部署附件會保留實際公開詞表供主管查看。
- 完成 `q`／`any`／`exclude` 深連結、自動搜尋與網址同步；相容 `all`／`not` 舊參數並限制最多 10 詞、每詞 2–80 字元，ChemoDrugStable 本身未修改。
- 部署後 smoke 會直接用正式網址的 `?q=<完整藥證>` 驗證 GitHub Pages 子路徑與自動搜尋，不再只靠手動填表測試。
- 回收、安全警示、風險管理及短缺資料以折疊的歷史官方關聯顯示，不加入仿單全文命中；來源、類型與日期不合規時建置失敗。
- 公開發布政策固定九個已審查官方資料集，清單少一個或多一個都不放行。
- 健保品項會保留規格、劑型、支付價、有效期間、藥商、給付章節與官方連結；畫面明示這不是目前給付或價格保證，外站網址與錯誤日期會停止建置。
- 網站每天以臺灣日期重算官方資料年齡；超過 14 天、日期缺少或在未來時會醒目警告，且不以較新的建置日期冒充資料日期。
- Pages 發布會在 `data-state` 預檢與 release 建置兩層拒絕超過 14 天的九來源 snapshot，稽核報告會留下實際年齡。
- 資料更新 workflow 也會在任何仿單 API 前檢查 snapshot 年齡；手動超過 14 天以零次仿單請求停止，要求改用 `refresh_all_nine`；排程自動更新缺少或過期 snapshot。
- 初次逐藥證與日期增量使用兩個授權邊界：張數只管初次建庫；日期窗可能回傳更多文件，手動須另外勾選增量授權，排程以 `TFDA_SCHEDULE_AUTHORIZED=true` 授權。
- 保留但不接入發布的歷史官方檔案抽查器（需逐次授權）：最多 100 個、每個只讀 64 KiB 檔頭、不保存內容，分辨 PDF／圖片／HTML／未知與失敗，外站及外站轉址會拒絕。
- Pages 候選版會在主管核准前產生一頁白話摘要，交叉核對 release、data-state、涵蓋率、發布權利及同義詞五份證據；任何數字、snapshot 或 commit 不一致時停止。
- 2026-09-16 已精確執行 25 次逐藥證 API：7 份有結構化仿單、18 筆無文件、0 失敗；未使用重試，沒有呼叫日期增量或官方檔案抽查。
- 真實小批發現並修正跨章節 AND／NOT、917 字短缺狀態上限及健保碼摘要重複；本機 22,494 張藥證網站約 295 MiB，Pagefind 約 94 MiB。
- 尚未建立遠端、推送、部署、建立雲端資源或大量呼叫官方 API。

## 目前目標

完成獨立、可正式上線且可交接的 TFDA 仿單搜尋成品；第一個功能里程碑是證明 Pagefind 能處理繁體中文醫療短詞、仿單章節結果及合理的全量容量。

## 下一步

1. Claude 審查 C-029 與既有目標文件差異，重跑離線測試及允許本機伺服器環境的 11 項 Chromium；通過後由 Claude commit／GitHub 操作，本輪 Codex 不執行。
2. 依 `docs/deployment.md` 設 Pages、四個 repository variables、可選 `FORMULARY_CSV_URL` 及兩個 environment；五張手動試跑時排程 variable 保持 false。
3. Claude 執行 5 張 → 授權後 500 張，檢查來源、涵蓋、資料 commit；手動首次發布由使用者本人按 Approve and deploy，確認 smoke 及核准紀錄 commit 成功。
4. 正式授權日更後才同時開啟兩個 TFDA 變數；驗證臺灣 10:23 排程及同程式 SHA 的自動發布。向 TFDA 確認正式頻率，累積代表性真實資料後重做容量／品質驗收。
5. 持續監控健保原始檔 95 MiB 保護線與九來源／增量 14 天限制；超限先停下評估儲存方式，不繞過檢查。

## 尚待確認

- TFDA 正式批次呼叫頻率。
- 全量結構化仿單涵蓋率與 Pagefind 索引大小。
- 若日後要加入 PDF、圖片、機關標誌或另有特別聲明的素材，須重新確認公開使用權利。
- 若日後直接複製 `TFDA-drug-info-search` 程式碼，須保存原作者同意的修改、公開部署、再散布及署名範圍；目前沒有複製第三方程式。
- GitHub environment reviewer 與自動 Pages 的實際設定及驗收；目前指定使用者本人 `LCCtaiwan` 核准。
