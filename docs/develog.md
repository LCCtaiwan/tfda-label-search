# 開發紀錄

## C-065（2026-12-31）

上游 run 52722043173 的 NHI 狀態 failed，下游 HIS2 run 52882132395 compare 停止、apply skipped。官方 [完整規定](https://www.nhi.gov.tw/ch/cp-13108-67ddf-2508-1.html) 的兩檔頁首 115.12.23，檔案修改 115.12.30；Word 6,730,017 bytes，PDF 3,912,978 bytes／436 頁。以 data-state db4435d2 既有完整原文核對 523486→523551 字元、649 區段、549 章（6 個父章），舊解析與既有規則完全相同；新解析唯一差異 9.69，單行補回 3(8) Ⅴ，12/01 歷史原文及 [元旦官方修訂對照表第 3 頁](https://www.nhi.gov.tw/ch/dl-104900-23c64986be5b4991943cd6b4460879b8-1.pdf#page=3) 新舊兩欄支持既有限制。用舊 registry 先驗證拒絕、確認原資料位元組完整；新版 registry 實際原檔更新、重跑及 publish_history 通過，兩版歷史、無新增或缺漏章節；未改 C-062 門檻，也未改院內資料或化療 GAS。新增兩次同版審核鏈測試，僅核對新來源指紋而非自動接受未知差異。

## C-064（2026-12-29）

從 C-063 建立 air/tfda-label-links。用 TFDA [InfoId 39](https://data.gov.tw/dataset/9117) 與藥證頁比對。12 張藥證有網頁章節，50 張有清單，共實測 99 個 PDF 連結。47 張可直達最近一次上傳的單檔並另附清單。安畢黴及意妥明的檔名含擬稿，速必一同時上傳兩檔，這三張只提供清單。外連與站內結構化全文分開，未逐頁審閱或推定核准版本。

發布前 Node 38、Python 210、Chromium 33 項通過。本機前端搭配 12/28 正式資料逐列核對 65 次，藥證與連結均相符。另抽查 7 筆站內全文可展開，桌機與手機無橫向溢位或主控台錯誤。未改健保碼路由或給付對照。

## C-063（2026-12-29）

從 C-062 建立 air/label-code-fallback。按食藥署[115 年 6 月公立醫療院所藥品使用情形](https://www.fda.gov.tw/tc/includes/GetFile.ashx?id=f639292295393405458&type=1)核對 A0386463EH、B024648100、B024649100、B024740100、B024741100 及 Insulatard 藥證。[113 年 6 月使用量第 28 頁](https://www.fda.gov.tw/tc/includes/GetFile.ashx?id=f638626964027483801&type=1#page=28)列出 Insulatard 的 KC00760299（IU）及 KC00760209（KIU）。歷史代碼只用來查仿單，不能據此推定現行給付。

Python 210、Node 36、Chromium 32 項通過。用測試瀏覽器載入本機 app.js、lookup.js 及 12/28 正式站資料，六個完整代碼各顯示唯一指定藥證，仿單全文皆成功展開，給付分頁無借用章節。KC00760209 仍有 5.1。檢視桌機與 390px 手機截圖，無頁面橫向溢位或主控台錯誤。此為發布前驗證。

## C-062（2026-12-26）

正式 115.12.23 同版 Word、PDF 在 12/24 補註日期。12/26 正常 HTTPS 下載兩檔成功；歷史 Word 全文與索引 SHA-256 相符。對照 523478 → 523486 字元、649 區段、548 個必要章號（6 個父章），唯一差異：9.20 Rituximab 第 2(3) 款增加「、116/1/1」；現行 PDF 同款核對一致。僅接納 rules_source.json 明列舊、新雙檔及全文 SHA、版本與差異章號完全相符的修訂；其他異動（包括回退、另一 PDF、全文不符、遺失章節、缺舊歷史）照舊停止。日期索引仍維持一個日期一筆，前一版 Git 資料提交不改寫，規則 meta 留存核對資訊。真實原檔以原本解析器重跑兩次及 publish_history，2 版歷史不重複、548 章完整；不修改 HIS2 程式、院內資料或化療 GAS。正式更新由既有 rules_only 及 HIS2 作業驗收。


## C-061（2026-12-23）

執行 51211942492 以 PDF 頁首 12/23 比對 Word 修改日 12/22，誤判為跨版。兩份官方檔案頁首均為 12/23，修改日均為 12/22。改為對照同類日期，保留完整性、同版指紋與防倒退檢查。

以 475cfd2 的品項、歷史與舊版條文在暫存目錄重跑兩次。新版本 523,478 字元，PDF 433 頁，548 個預期章號均找到，6 個沿用父章，重跑未重複建立版本。Python 209 項及 Node 35 項通過，涵蓋頁首拆字、日期衝突及異常時保留原檔。

## C-060（2026-12-18）

查核 19 次既有下載紀錄，Word 指紋均相同。藥品標示的章號從 545 變成 548，不能視為 Word 增訂。改為獨立切分官方文字，保留通則、節標題和附表。12/01 基準有 522,545 字元，正文 632 個不同章號。原站的藥品索引章數分開計算。

修正第一個章號位於字元 0 時的順序，單元測試已涵蓋。Python 206、Node 35、Chromium 31 項通過。另用正式 Word 與本機模擬新版核對第 9.29 章、版本切換、行底色、兩個日期待核對及單一基準。1280 和 390 像素檢視，無主控台錯誤。只發布官方文字，模擬異動不納入。

## C-059（2026-12-18）

基準 C-058（2a46738），正式站從 manifest 資料時間直接截取 UTC 日期。改用 Asia/Taipei 顯示及檢查時效。已核准獨立分頁，在原分頁列新增第三項，不變更原搜尋排序或條文發布流程。官方附件與每日完整條文分開，公開資料只取公告及對照表，沒有院內對照、個別清單或私人流程連線。

5 個 PDF 的 SHA-256、欄名、章號及標題生效日通過檢查。以 Poppler 對照 12 頁的欄文字（忽略空白、正規化字形）。第 1150059482 號附件第 3 頁的左欄右括號伸過中線，Poppler 裁切右欄時重複帶入，已目視確認原文只出現一次，保留依字元中心分欄的結果。

首次瀏覽器測試有 1 項仍斷言兩個分頁，4 項載入逾時。更新 DOM 順序斷言及本機測試伺服器連線佇列後重跑。npm test 通過 Python 201、Node 35 項，npm run prepare:e2e 後以兩個 worker 跑 Chromium 29 項通過。以正式站的公開目錄、健保對照及章節資料在本機核對 Tarceva 9.29、Tolvaptan 2.13.2、5 份公告與 8 對文字。1280 及 390 像素無主控台錯誤或頁面橫向捲動。未宣稱已驗證所有公告或給付資格。

## C-058（2026-12-18）

週一重用原工作流程，其餘六天跳過仿單同步與九來源下載。週一預判快照到下週是否仍在 14 天內，避免日更在兩次週更間使用過期來源。遇到未完成進度不能以新清單覆寫。沿用發布授權、版本釘選與失敗保留機制。

在 4ecb92f 資料副本實際下載 Word 及 PDF，得到 2026-12-01、433 頁、548 章。九來源預檢及完整資料驗證通過，增量落後 3 天。Python 201 項、Node 33 項、YAML 與 17 段 shell 語法通過。未以此測試代替 GitHub 排程或線上驗收。

## C-057（2026-12-18）

C-056 在一般 Chromium 分頁可連查。在允許腳本但限制原生表單的 iframe 重現 Enter 無反應，瀏覽器在 submit 事件之前就擋下表單。無法據此確定使用者當時的環境。現在搜尋框 Enter 和按鈕點擊直接走同一個頁內查詢，保留 submit 相容處理。排除組字和按住 Enter 的重複事件。

保留原排序優先權，再比對藥名與成分的空格和連字號差異。英文與中文相近拼法僅在無結果時顯示，須由使用者另選才查詢。未改代碼、對照資料、仿單來源及排程。

以 C-056 公開目錄 22,537 筆在本機測試一般分頁及限制表單的嵌入頁。連查、相近拼法、分頁及未提供全文時的官方網址均符合預期，頁面各載入一次，主控台無錯誤。檢視 1280 及 390 像素畫面。未連線核對食藥署檔案。Node 33、Python 200 項通過。首次四個瀏覽器工作程序同跑遇到本機伺服器連線重設，改以單一程序完整重跑，Chromium 26 項全部通過。

## C-056（2026-12-18）

C-055 遇到未允許的父子關係會退回整節純文字。此次允許 td、th、li 下的 table 與 td 下的 li。只在顯示時替單獨的 li 補 ul。保留原文核對、非法跨距及不平衡結構退回機制，無藥名特例。新增解析器及手機 Chromium 測試。

本機核對 6f16231 與 C-055 的 9923cf2，僅核准紀錄不同。以原資料與 C-055 的排版結果比對 10,481 份仿單，258,703 個非空章節不變，72 節與先前逐格驗證的候選結果相符。解析表格由 30,625 增至 30,925 張。Python 200、Node 31、Chromium 24 項通過。正式發布後需以該次 release ID 檢查 70 張藥證的 72 節與來源表格是否相符。

## C-055（2026-12-18）

原擷取流程把 HTML 區塊換行合併為空格，但資料分支仍保留來源 HTML。於 static_release 處理既有及新文件，僅傳遞排版類型、UTF-16 位置和數字屬性。前端只從 content_text 切片，組合後再次比對原文。獨立長段落超過 180 字元時以完整中文句末分段。適應症沿用原欄位與兩行預覽。未改健保條文或資料更新排程。

本機以 9923cf2 與公開站索引比對 10,481 份仿單、258,775 個非空章節。110,848 個章節產生排版位置，還原 30,625 張表格。72 個含表格的章節退回純文字並提示核對。以本機資料測試 Enhertu、Glucophage、Augmentin、Lipitor、Keytruda、Plavix、Panadol、Ozempic、Herceptin，320–1440 px 抽查原文、表格數、整頁溢位與 console，未發現錯誤。Node 31、Python 199、Chromium 23 項通過。本機驗證不代表已上線或逐張表格完成人工核對。

## C-054（2026-12-18）

移除搜尋區的前兩句，頁尾採用「非官方查詢工具」短標示。發布前檢查仍要求資料來源、授權及非官方標示，並檢查病人隱私提示。發布前檢查及審核摘要測試 12 項、Chromium 端對端測試 22 項通過。以測試資料及隔離的側欄設定驗證 tab=nhi 與 tab=label 連結，桌機及窄版畫面正常，未更改擴充功能設定。

## C-053（2026-12-18）

由公開來源建立獨立健保碼索引，依資料日和官方藥證連結判定，無唯一藥證也能顯示條文。公開更新流程無院內憑證引用。以合成資料檢查失效列、無藥證、唯一藥證及歧義，並檢查不再引用私人資料的工作流程。Python 195 項及 Node 30 項通過。瀏覽器平行測試有三次首頁載入逾時，單一工作程序重跑 22 項全部通過。以正式公開資料建置索引並在本機桌機與手機核對有無條文、藥證的六種查詢，無主控台錯誤。

## Current Goal

「健保給付與電子仿單查詢」：基本資料查藥 → 健保／仿單兩分頁，去重健保章節卡、藥證適應症與展開後載入的仿單。搜尋不包含條文全文；歷史 Pagefind 紀錄保留作決策證據，現行不使用。

## Stack And Run Commands

現行技術：

- 靜態前端：HTML、CSS、JavaScript。
- 資料更新：Python 3、GitHub Actions。
- 查詢：精簡藥品基本資料索引；健保原文獨立 JSON。
- 發布：GitHub Pages。

實際使用命令：

```sh
npm install --cache .npm-cache
npm test
npm run build -- \
  --input tests/fixtures/pagefind-search-sample.json \
  --input tests/fixtures/structured-real-sample.json \
  --output site
npm run serve
```

## Decisions

- TFDA 仿單、全臺健保及安全資訊已超出化療調配專案範圍，因此建立獨立專案。
- 健保資料仍與藥證及仿單密切相關，保留為本專案的輔助資料，不再拆成第三個網站。
- `chemodrugstable-query` 保持不變；新網站日後以網址參數接收藥名、藥證或健保碼。
- Pagefind 是第一個正式候選搜尋層，必須以真實資料驗證，不能只依官方說明認定可行。
- 2026-11-24 起結構化電子仿單（`GetDrugDoc`）為唯一仿單內容來源；不使用 PDF／圖片備援，缺件只連食藥署仿單頁。
- 任意關鍵字搜尋至少支援中文二字詞；規格中的三個詞只是驗收樣本。
- 原作者已表示同意使用 `TFDA-drug-info-search`，但正式移植前仍應保存同意範圍及署名方式。
- 未經另外明確授權，不推送、部署、建立付費資源或大量呼叫官方 API。

## Completed Work

### 2026-12-05：C-052 新批價碼先查院內查詢頁

- Checkpoint：接續 C-051；已讀 AGENTS、指定任務書／spec、README、PROGRESS、相關開發與交接清理紀錄。機器 air，分支 `air/hospital-lookup`，HEAD `df314eb`；開工僅任務書未追蹤，原檔保留未改。`git fetch origin` 無法寫入 worktree 外共用 Git 目錄的 FETCH_HEAD（Operation not permitted），未取得遠端更新；未繞過限制。
- 新增 `hospital_lookup.py`：標準函式庫 HTMLParser、CookieJar 與 urllib；GET 收集 hidden 與按鈕值，POST 至原網址、帶繁中語系與瀏覽器 User-Agent。GET／POST 各限 32 MiB、300 秒，初始網址／轉址／最終回應皆限 HTTPS。解析至少十欄的資料列，略過表頭、保留使用中優先及空白／專案進口字號；表單缺漏、空結果與傳輸錯誤以不含私密內容的錯誤失敗。
- `update_mapping` 只對新啟用品項呼叫一次可選 lookup；既有列與不適用規則優先保留。院內字號經共用 `license_code` 轉碼，須在有效藥證且英文品名／同證官方成分有交集；純中文須與中文品名有連續兩字交集。TFDA `ingredients.raw` 存在時沿用官方 parser 取得成分，另使用同證健保成分，未加依賴或網路請求。
- 無效、註銷或品名不符則在候選前加院內登載註記，回原本三步；專案進口只在自動結果待確認時標無藥證。成功記 `lookup=ok`，`lookup_used` 計最終採院內查詢的新增列（含專案進口）；失敗記 failed 並退回原比對，未設定或無新碼為 unused。CLI 從環境讀網址、只輸出合計與狀態；workflow 僅新增指定步驟的一行 Secret env。
- 合成測試：表頭／重複碼／巢狀標籤與表格、空白／專案進口；完整 WebForms 欄位、原網址 POST、共用 cookie opener／語系／timeout；HTTPS 與降級轉址拒絕、GET／POST 大小邊界、壞表單／空回應／私密錯誤隱藏。涵蓋英文／括號商品名／中文／成分命中、無健保品項的 TFDA 成分、通用詞及單字中文拒絕、不符／不存在／註銷回退與候選保留、專案進口、單次查詢、無新碼不查、既有列不變、CLI 三種狀態。guard 以 `git ls-files` 檢查追蹤檔無私密主機關鍵字，新增未追蹤程式／測試另作同項檢查；workflow 網址只能從 Secret 注入。
- 工具檢查 pass：`python3 -m unittest discover -s tests -q` 全套 197 項通過（輸出留 `/tmp/tfda-hospital-lookup-tests.log`）；PyYAML 解析 refresh workflow，22 段 run script 替換 Actions 表達式後逐一 `bash -n` 全部通過；`git diff --check` 通過。初輪新增 CLI 測試插入位置錯誤造成 NameError，已修正，保留原測試內容並全套驗證。
- 自己檢查：workflow 差異只有指定的一行 env；所有本輪 fixture／URL／名稱皆為合成，未輸出查詢內容或原始例外，無新套件、外部寫入、commit、push 或部署。使用者驗收、真實院內頁、正式 Secret 與 Actions 未驗證。
- 偏離／補充：功能依任務書完成；額外更新 PROGRESS 以遵守專案規則，增加空表單／空結果、格式錯誤與 HTTPS 降級防護及相應測試。TFDA 成分檔沿用既有來源，可讓無健保品項仍依成分核對。原有未追蹤任務書不屬本輪新增交付。

### 2026-12-04：C-051 院內品項仿單覆蓋

- Checkpoint：機器 air，`air/formulary-coverage`／HEAD `6a2105f`，開工乾淨。先讀指定 design／plan、AGENTS、README、現行 SPEC、PROGRESS 與相關紀錄；未接觸真實院內表或私人對照資料。變更序號接 CHANGELOG 的 C-050，較舊 PROGRESS 的 C-047 保留為歷史。
- 對照與覆蓋：`tools.pipeline.formulary_map` 以 UTF-8 CSV、批價碼穩定排序及原子替換讀寫；只新增目前啟用的新碼，不修改既有列或人工判定。健保資料沿用 `official.build_bundle`，藥證代碼沿用 `static_release.license_code`／`LICENSE_PREFIX_CODES`，不複製代碼表。
- 比對：健保同價與英文字詞交集先比較交集數、劑量數字、ATC 前五碼、有效日期，再嘗試括號商品名對健保英文名及有效藥證英文名。排除通用字與成分詞；同一藥證的歷史列去重，同分不任選、候選最多四張，已註銷／清單缺少者保留待確認。指定非藥品規則標不適用，無候選不擅自標無藥證。
- 查詢接線：明確藥證優先清單最後套在既有藥名與 pending 狀態排序之上，其餘維持原順序；未提供或檔案不存在時完全維持原排序。對照或缺口明細不進 structured state。日期回補、增量、官方來源下載、data-state 格式與 Pages 發布未修改。
- workflow：Secret guard 缺少時只印「院內對照未設定，略過」。啟用時私人 repo、院內 CSV、優先清單與 SSH 金鑰只位於 `$RUNNER_TEMP`；單次院內 CSV 供 update／coverage 共用。data-state 成功提交後才算覆蓋、commit／push 私人 mapping.csv、coverage.json、coverage.md；私人 push 失敗沿用 shell 非零退出，不偽裝成功、不回退已完成的 data-state。沒有公開明細 summary／artifact，也沒有呼叫 issue API；通知留給私人 repo 自行處理。
- 驗收修正：`formulary_update` 是唯一允許 `continue-on-error: true` 的步驟，失敗不會寫入 `FORMULARY_PRIORITY_FILE`，公開仿單同步與 data-state 提交繼續；coverage／私人 push 仍要求 update outcome=success。提交後另以 `!cancelled()` 及 update outcome=failure 判定，只印「院內對照更新失敗，已略過覆蓋檢查」並 exit 1；always 清除暫存與既有公開摘要保留。新增合成資料測試，實跑 update shell／CLI，僅替換下載；成功、下載失敗與 mapping 格式錯三種情境均接續執行仿單 stub 及本機暫存 data-state repo 提交，失敗者驗證無優先清單、舊 mapping 保留、最後才報錯且不洩漏合成私密字串或 URL。此為本機測試，不是正式 Actions 驗收。
- 測試調整：`tests/test_workflow_guards.py` 對 continue-on-error 僅開放上述單一步驟；全套初輪另發現 `tests/test_nhi_rules.py` 的舊檢查禁止整份 workflow 出現此設定，同步限縮為排除 update 步驟，其餘原檢查保留。本輪依使用者要求未對專案執行 fetch、add、commit 或 push。
- 唯一實作偏離：私人 repo 改用部署金鑰直接 `git clone`，未用任務書指定的 actions/checkout。固定 SHA 的 [checkout input-helper](https://github.com/actions/checkout/blob/3d3c42e5aac5ba805825da76410c181273ba90b1/src/input-helper.ts) 拒絕 workspace 外路徑；[runner 的 Node action handler](https://github.com/actions/runner/blob/main/src/Runner.Worker/Handlers/NodeScriptActionHandler.cs) 又會覆寫 action 的 GITHUB_WORKSPACE，不能靠 step env 解決。為守住院內明細不得出現在公開工作目錄的硬限制，使用原生 Git／SSH，不新增依賴。部署金鑰 0600、SSH 僅指定該身分並嚴格核對 [GitHub 公開 host key](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/githubs-ssh-key-fingerprints)，憑證只留私人 clone 的本機 config；always 清除本輪建立的暫存金鑰與私人檔案。
- 測試全部新增資料為合成：對照欄位與原文 roundtrip、新碼／停用／人工保留、三步各別命中、四種計分依據、歷史價、重複健保列、同價歧義、註銷與缺少藥證、非適用規則、終態優先排除、全部覆蓋分類／零與非零缺口、Markdown 跳脫、損壞輸入保留舊檔、CLI 只輸出總數與失敗不洩漏列／路徑。workflow shell 以本機合成 bare repo 驗證私人三檔推送、重複空提交及 push 失敗；不連線 GitHub，未把替代測試當正式 Actions 成功。

工具檢查：

```sh
python3 -m unittest discover -s tests -q
# 驗收修正後 181 tests，OK，28.783s（含更新失敗後的公開提交與延後報錯測試）。
node --test tests/*.test.mjs
# 27 pass；1 fail：deployed-smoke 無法載入 @playwright/test（ERR_MODULE_NOT_FOUND）。
# 依任務書允許排除 deployed-smoke，未安裝依賴：
# selected_files 為 tests/*.test.mjs 排除 tests/deployed-smoke.test.mjs 的 Bash 陣列。
node --test "${selected_files[@]}"
# 27 pass，0 fail，58.560s。
```

- 驗收修正後以 PyYAML 解析 refresh workflow、逐一 `bash -n` 檢查 22 段 run script，全部成功；`git diff --check` 通過。本輪未重跑 Node，上列為前輪結果。自己檢查確認公開 state 的 git add 白名單不變，私人資料不進公開 summary／artifact，新程式無第三方依賴。使用者再次驗收、真實 SSH／Secret、Actions 平台及私人 issue 通知尚未驗證。
- Git 限制：前輪 `git fetch origin` 因無法寫入 worktree 外共用 `.git/worktrees/tfda-formulary-coverage/FETCH_HEAD` 而得 Operation not permitted，未取得最新遠端。前輪實際執行 `git add --` 指定當時十個檔案，同樣因無法建立該目錄的 index.lock 而 exit 128，未完成暫存，故沒有建立 commit；未繞過沙箱、未對外 push 或部署。本輪依使用者要求不 commit，由使用者接續審查及提交本功能相關變更。

### 2026-12-02：C-047 結果分頁與官方核准適應症

- Checkpoint：接續 C-046；依使用者指定仍在 air/classic-layout，不操作 `.git`、main 或遠端。機器 `~/.machine-role` 為 air。使用 `/tmp/tfda-c047-before/baseline.json` 和開工副本比對來源，不使用 Git。
- 成果：結果頂端健保／仿單分頁，預設健保；切換只改 hidden／ARIA／網址，保留現有 DOM 與已載入仿單、不重載或呼叫捲動。tab=label 可分享／重載，q／license 限定範圍及上一頁下一頁保留。方向鍵環繞切換、Home／End、roving tabindex、tablist／tabpanel 關聯齊全。
- 官方資料：驗證本機 `output/authorized-real-20260916/official/current` 九來源 snapshot 的 SHA／來源／筆數。實際欄名是 `適應症`（InfoId 36），active_catalog 逐字帶入每張 public catalog row；不 trim、不從仿單／英文欄推論、不加入搜尋。二行 clamp 只改顯示，原文仍在 DOM；缺值為來源未提供。
- 容量：catalog schema 2 以 columns 新增 approved_indication／indication_preview／indication_path，前端相容舊七欄。先嘗試全部內嵌；超過既有 10,000,000 bytes 時只移出必要的長文，前 80 Unicode 字元作原文預覽、完整原文按藥證分檔，展開才讀；仍超限則失敗並保留上次輸出，網站 900 MB 關卡保留。分檔驗證藥證／source_field／預覽一致，失敗有訊息可重試，不當成無資料。
- 真實離線量測：snapshot authorized-20260916-01（2026-09-16），22,494 張唯一有效藥證，22,493 張有適應症、1 張缺值；原文合計 2,418,551 UTF-8 bytes。以既有同版 release documents 加官方適應症，catalog 6,455,636 bytes，分檔 0 個／0 bytes。結果存 output/indications-c047/measurement.json。這是容量建置，不是今日官方更新或正式可發布 release。
- 量測過程第一個暫存分批輸入誤留總 document_count，builder 正確拒絕，沒有輸出成功站；改為各批實際筆數後成功，沒有改產品驗證或放寬關卡。命令為 python3 /tmp/tfda-c047-measure.py（驗證成功，暫存 count 失敗）及 python3 /tmp/tfda-c047-measure-build.py（重用已驗證輸入、修正各批 count，成功）。未連網。

工具檢查（離線）：

```sh
python3 -m unittest discover -s tests -p 'test_indications.py'
# 2 tests，OK；官方欄位／空值／非字串、逐字保留及正式 fixture release 公開欄位
node --test tests/lookup.test.mjs tests/deployed-smoke.test.mjs tests/lookup-build.test.mjs
# 17 passed，0 failed
python3 -m unittest discover -s tests -p 'test_*.py'
# 160 tests，OK，260.628s
node --test tests/*.test.mjs
# 30 passed，0 failed
node scripts/build-lookup.mjs --input tests/fixtures/lookup-sample.json --input tests/fixtures/structured-real-sample.json --nhi-rules tests/fixtures/nhi/rules.json --output site
# exit 0；catalog 1,890 bytes，indication files 0
node scripts/prepare-e2e.mjs
# exit 0；114 張，catalog 18,185 bytes，indication files 0
node node_modules/@playwright/test/cli.js test
# exit 1；127.0.0.1:4173 socket.bind PermissionError，Chromium 未啟動
node node_modules/@playwright/test/cli.js test --list
# exit 0；22 tests，只證明測試可載入，不等於實跑通過
```

- `node --check`：web/app.js、web/lookup.js、scripts/build-lookup.mjs、scripts/verify-deployed.mjs、tests/e2e/search.spec.mjs 共 5 檔成功。Node 容量案例實際產生超過 10 MB 的長文、驗證回退分檔、完整原文／emoji 前綴／實際 bytes 及保留舊輸出。既有搜尋與深連結檢查保留，E2E 依新分頁改選擇器；沒有刪除保留行為的檢查。
- 自己檢查：適應症使用 textContent，不插入 innerHTML；沒有新增儲存、API、套件或官方下載。使用者驗收／瀏覽器視覺及操作／console／手機橫捲尚未驗證。沙箱限制未繞過；需協調者在允許 localhost 的環境重跑 22 項，再由使用者驗收。

### 2026-12-02：C-046 原健保頁版型與按需仿單

- Checkpoint：讀取 AGENTS、README、PROGRESS、相關開發紀錄與現有資料／前端／測試。機器 air；分支／base 依使用者提供 `air/classic-layout`／main `467fa12`，未讀寫 `.git` 或切動 main。開工來源副本及 hash 在 `/tmp/tfda-classic-before`。未連網、TFDA API、push 或部署，也未修改 chemodrugstable-query。C-045 的 7.1 決定及每週排程已由協調者接續處理，本輪不改資料流程。
- 參考檢查：實際閱讀本機 output/classic-ref/template.html，並用 view_image 看 old-nhi.png 與 old-nhi-2.png。按使用者明確授權重用原模板 CSS 色票、header、notice、search、meta/pill、group/rule/details 與 labels/label-row，參照卡片上下排列、章號 badge、品項計數與官方連結；不自創新風格、不搬入 39 MB HTML 資料、日期篩選或 innerHTML 字串 renderer。來源與改動範圍補在 docs/nhi-port.md。
- 查詢：web/lookup.js 與 catalog schema 不變。所有命中藥證的健保碼透過 index 對應章節，Map 依章號去重、依健保碼去重、保留該碼的全部命中藥證。章節卡的品項 details 展開才建立代碼與藥證連結。章節原文沿舊 ruleLineKind 分為 chapter-title／section／subsection／detail，web/rule-text.js 僅按 offset 切片並使用 textContent，保留原字、空白及換行；max-height 520px 捲動框。raw rule_url 只接受指定健保官方 HTTPS 主機；沒有章節連結就連規定頁，不捏造章節 PDF。
- 仿單：下方每藥證一張舊樣式卡，50 張一批；有 document_path 才有收合的「仿單全文」，toggle 展開才 fetch，loading 防重複、成功後重開不重抓、失敗可收合後重試。沿用 splitLabelText、原文／版本／日期、章節目錄、捷徑與展開／收合操作。多張仿單 id 加入 document hash 前綴避免衝突，明確章節 hash 深連結可展開自己的仿單；普通 q／license 不預抓文件。正式 verify-deployed smoke 同步改為檢查藥證卡、展開全文後核對目錄、原文、q／license 兩個入口及手機寬度。
- 資料界線：目前公開 catalog 僅 7 欄；document JSON 是 license／版本／章節，沒有獨立 TFDA 核准適應症或藥證劑型欄位。原始資料或部分仿單有「適應症」「劑型」文字，不在卡片補造或改以 NHI 劑型冒充。對照含歷史列、沒有公開有效起迄日期篩選，所以摘要用「本次對應健保碼 N 筆」而不是「符合健保日期條件」；仍維持原查詢規則。
- 移除：刪 web/nhi-checklist.js、tests/nhi-checklist.test.mjs、tests/fixtures/nhi/checklist.txt，移除所有 checkbox、事前審查 tag、mark 與原句摘要。原試驗中的父章 metadata 驗證測試保留到新 rule-text 測試，原正式條文若含相關字詞仍原樣顯示。README 移除操作文件；無其他獨立清單文件可刪，歷史 changelog/develog 保留決策記錄。
- 保留：健保更新失敗／尚未取得與錯誤原因、版本／檢查時間、過期警告、非官方免責、署名、q／license 深連結／上一頁／下一頁、iframe 內連結與資料載入失敗提示；NHI 缺檔或缺章不影響藥證卡及仿單展開。網站 title、h1、README 與現行文件名稱統一「健保給付與電子仿單查詢」。不再保留已被新版取代的雙欄閱讀器、黏住頁首、窄版收合搜尋與暗色模式測試。
- E2E：重寫 18 項，涵蓋 reference 色票／版型、未改的 5 種精確查詢、跨碼與跨藥證章節去重、品項 details、階層縮排／逐字原文／捲動框、展開才抓仿單及重開不重抓、多份 id、版本／原文／TOC／鍵盤／hash reload、license 優先、歷史導覽、50→100→110、320–680px 無橫捲、XSS、錯誤／重試、NHI 警告與首次無版、日期新鮮度、外連隔離／iframe 及正式 smoke。刪除的舊檢查限於移除的 UI；搜尋與深連結驗收保留。

工具檢查（離線）：

```sh
node --test tests/rule-text.test.mjs
# 3 passed, 0 failed
python3 -m unittest discover -s tests -p 'test_*.py'
# 初輪 158 中有 5 個署名預檢 error：新聲明插入「或健保署」破壞固定必要字串。
# 已改回完整「本網站不是食藥署官方網站」並另說非健保署，沒有放寬預檢。
# 最後 158 tests in 5.894s, OK
node --test tests/*.test.mjs
# 28 passed, 0 failed，最後約 2.09 秒
node scripts/build-lookup.mjs --input tests/fixtures/lookup-sample.json --input tests/fixtures/structured-real-sample.json --nhi-rules tests/fixtures/nhi/rules.json --output site
# exit 0，5 張藥證、56 個仿單章節，catalog 812 bytes
node scripts/prepare-e2e.mjs
# exit 0，114 張藥證、5,506 個仿單章節，catalog 16,126 bytes
# E2E 新增第二張命中藥證的獨立測試健保碼，未複製 ATC，原 q 回歸仍通過。
node --check web/app.js
node --check web/rule-text.js
node --check scripts/verify-deployed.mjs
node --check tests/e2e/search.spec.mjs
# 全部 exit 0
node node_modules/@playwright/test/cli.js test --list
# 18 tests，可載入，不代表執行通過
```

- 工具檢查受阻：`node node_modules/@playwright/test/cli.js test` exit 1，webServer 的 127.0.0.1:4173 socket.bind 得 PermissionError: [Errno 1] Operation not permitted，Chromium 未啟動。未繞過環境限制，沒有新頁截圖／手機／console／lazy fetch／操作通過證據；只看過 reference，不能宣稱已完成視覺驗收。使用者驗收尚未進行。
- 自己檢查：以開工副本比對來源範圍，確認 web/lookup.js、catalog builder、官方資料工具與 workflow 不變；搜尋規則不變、只調整 E2E fixture 的最小章節關聯。程式插入資料均用 DOM/textContent；已無 prior-review module 依賴或 innerHTML，原文單元測試逐字通過。新頁產物未提交，原參考 HTML／截圖未修改。
- 未完成／接續：協調者於可啟動本機 server 的環境跑 README 全套及 18 項 Chromium，對照兩張舊頁截圖檢查桌機／手機、條文縮排與全文 lazy fetch，再交使用者驗收。所有變更未提交，由 Claude 審查及提交，這輪不改 main 或外部網站。

### 2026-12-02：C-045 固定來源、章號回歸與桌機頁首

- Checkpoint：先讀 AGENTS、README、PROGRESS、相關開發紀錄及來源／前端／測試。機器 air；分支與 HEAD 採使用者提供 `air/nhi-merge`／`a4aba00`，沒有讀寫 `.git`、fetch／切分支／commit／push／部署或連網，也沒有 TFDA API。開工來源副本與 SHA-256 清單在 `/tmp/tfda-c045-before`，原有修改保留。未修改 chemodrugstable-query。
- A 依據與變更：協調者提供規定網頁 403／Cloudflare challenge、固定檔案 200 的實測結果，本輪未連線重驗。rules_source.json 恢復指定的 rulesDocx／rulesPdf，rulesPage 僅保留官方連結，不 fetch；移除 find_whole_rules_file、LinkParser 與不使用的 HTML imports。版本防倒退、同版 Word／PDF 雜湊不得改變、PDF 日期／頁數／完整性檢查保留。README、部署及移植維護文件明示：健保署換檔案網址時由維護者更新設定，不自動找頁面或繞 challenge。
- B 章節：Word HEADING 要求完整章號後立即接句點，避免 0.2×、2.5毫克、2.5xULN、3.1歲、8.1~7 等內文誤當標題；預期章號只來自品項 benefit_chapter，update_rules 不再把所有偵測標題當成必需章。依使用者指定的舊行為，重複章號採第一段，缺子章回退父章，matchedChapter 記錄實際章號，前端顯示父章說明。Python／JS 驗證對照須為合法祖先；既有 schema-1 JSON 可讀取省略標點的歷史標題，只有新 Word 標題偵測採嚴格格式，不改寫原文。縮減檢查改以新預期章號與舊版鍵的交集比較，避免由全文件選取改為品項選取後，單因選取範圍改變而誤報；文字量／版本檢查保留。
- 回歸 fixture：tests/fixtures/nhi/heading-regressions.txt 只有 1,368 bytes，從本機 Word 取短行片段並移除行尾空白，沒有放入整份文件。涵蓋 0.2／0.3／0.4／0.5／2.5／2.18／3.1／3.2／4.1／8.1／9.32.1／9.32.2，另測首次優先、父章、未被品項引用的標題不強制收錄，以及固定 fetch 白名單只允許設定中的 Word／PDF，不允許規定頁。
- C 網站：統一 title／h1／description／文件中的現行名稱為「藥品仿單與健保給付查詢」，按鈕為「查詢」；歷史開發紀錄與真實路徑不改寫。桌機精簡 header、免責／過期／涵蓋區的字級、padding、margin，搜尋框與按鈕並排；免責全文仍可見，過期警告未隱藏，手機既有行為保留。開工比對確認原 E2E 全部檢查保留，只替換按鈕 selector；新增桌機首屏／過期可見／網站名稱測試，另加父章 metadata 的 Node 測試。

真實資料驗證（B：revise，離線執行，沒有放寬缺章）：

```sh
python3 /tmp/tfda-c045-real-check.py
# exit 1；真實 Word／PDF／品項來源均為 output/nhi-real，fetch 注入只作本機 copy
# expected_chapter_count=545, chapter_count=544, not_found=["7.1"]
# Word extracted text_chars=522545；六個 parent fallbacks，見下
# rules_json_bytes=null；更新在驗證時失敗，沒有產生 output/nhi-real/c045-verified/rules.json
```

- 六個父章對照：1.3.2.6 → 1.3.2；2.1.1.6 → 2.1.1；2.1.5.2 → 2.1.5；2.6.4.2 → 2.6.4；5.2.2.1 → 5.2.2；13.3.3 → 13.3。
- `7.1` 原始行為 `7.1\t.消化性潰瘍用藥：`，號碼與點之間有 tab，與本輪「立即接點」規格不同。依使用者明確要求不 hack、不略過、不產生少一章的成功版本，待協調者決定。完整 update_rules 已使用實際 inspect_docx、pdfinfo、pdftotext、日期與版本檢查，只替換 fetch 為白名單本機複製；呼叫恰為設定中兩個固定官方 URL，沒有規定頁或任何網路。輸入文件未修改；沒有 rules.json，因此容量不是 0-byte 空檔，而是無新檔可量測。離線腳本與報告在 `/tmp/tfda-c045-real-check.py`、`/tmp/tfda-c045-real-report.json`。

工具檢查（離線，pass）：

```sh
python3 -m unittest discover -s tests -p 'test_nhi_rules.py'
# 初輪 13 tests, OK；後續另加品項選取測試納入全套
python3 -m unittest discover -s tests -p 'test_*.py'
# 初輪 156，最後 157 tests in 6.448s, OK
node --test tests/*.test.mjs
# 30 passed, 0 failed，約 2.78 秒
node scripts/build-lookup.mjs --input tests/fixtures/lookup-sample.json --input tests/fixtures/structured-real-sample.json --nhi-rules tests/fixtures/nhi/rules.json --output site
# exit 0，5 張藥證、56 個仿單章節，catalog 812 bytes
node scripts/prepare-e2e.mjs
# exit 0，114 張藥證、5,506 個仿單章節，catalog 16,114 bytes
node --check web/nhi-data.js
node --check web/app.js
node --check tests/e2e/search.spec.mjs
# 全部 exit 0
node node_modules/@playwright/test/cli.js test --list
# 25 tests，可載入，不是實跑通過
```

- 工具檢查受阻：`node node_modules/@playwright/test/cli.js test` exit 1，webServer 在 127.0.0.1:4173 socket.bind 得 PermissionError: [Errno 1] Operation not permitted，Chromium 未啟動。沒有繞過 sandbox，不能宣稱桌機內容首屏、免責／過期可見、手機橫捲、console、視覺或使用者驗收通過。
- 自己檢查：以開工副本檢查範圍與新行空白；既有 E2E 除查詢按鈕 selector 外保持逐字不變，CSS 只調桌機間距及表單配置；健保失敗仍沿 C-044 保留上一個成功版與獨立仿單更新。正式檔案沒有提交，所有來源修改未提交。
- 7.1 決定：章號與句點之間允許空白／tab（`HEADING` 改為 `[ \t]*\.`），加回歸測試。真實離線重跑 update_rules：545／545 章全部找到（6 章回退父章），版本 115.12.1（2026-12-01），rules.json 1,114,219 bytes，226 章提及事前審查。Python 全部、Node 30、Playwright 25／25 本機通過；已核對桌機首屏截圖。尚未合併 main、未觸發正式排程。
- 未完成／接續：合併 main 後由正式排程首次抓取真實條文並發布；請確認執行摘要的健保狀態。

### 2026-12-02：C-044 健保更新失敗與仿單流程分離

- Checkpoint：先讀 AGENTS、README、PROGRESS、相關開發紀錄與 workflow／NHI／release／前端程式。機器 air；分支／HEAD 採使用者提供的 `air/nhi-merge`／`9b2e292`，未查 Git。依限制未讀寫 `.git`、提交／推送／部署／連網／呼叫 TFDA 或下載官方檔案。開工來源副本及 SHA-256 清單在 `/tmp/tfda-c044-before`，保留既有工作。
- 根因：健保 updater 的 exit 1 直接變成 refresh step 失敗，後續仿單步驟被預設 success 條件略過；state／release 也要求規定檔存在。因此不能只吞 exit code，必須把獨立失敗狀態一路帶到公開資料。
- workflow 修正：NHI 專用工具安裝與下載放在明確 if／else，保存真實 exit code；不是對整個 job 使用 continue-on-error。新增 `tools/nhi/status.py` 將 updater 結果（或崩潰／工具安裝失敗的替代失敗訊息）原子寫入 `nhi/status.json`，同時輸出 `::warning::` 和 GITHUB_STEP_SUMMARY。raw updater 仍 exit 1，既有 `rules.json` 不動。健保失敗可繼續仿單；仿單 shell、partial-progress、commit gate 和成功排程發布條件未更改。
- 資料狀態：status 單獨記錄 `nhi_rules_status`（ready／failed）、`nhi_rules_last_error`、`nhi_rules_last_checked_at`，納入 data-state manifest 的內容、容量及 hash。release 與 public index／manifest 帶同一組欄位。失敗且有舊版時重新驗證並沿用；失敗且沒有舊版時 `available:false`／`meta:null`，不寫公開空 rules。舊版缺少新章號會寫 `missing_chapters` 並在頁面報錯，不阻擋新仿單、不製造條文。沒有狀態的歷史資料標 unknown、無健保輸入的離線建置標 unavailable，都不假裝最近檢查成功；新成功狀態清除舊錯誤。
- 前端：從同一份 index 取得狀態，不多加 fetch。有舊版時明示「健保條文最近一次更新失敗，目前顯示 X 版本（日期）」及原因／檢查時間；首次無版時顯示「健保條文尚未取得」，不請求不存在的規定檔，仿單正常顯示。規定版本與最後檢查時間分開，避免拿失敗日期冒充資料更新。沿用既有錯誤樣式，沒有擴張 UI 功能。
- 新測試：依 `test_workflow_guards.py` 的 shell 執行風格，實際抽出 workflow 的下載／狀態／仿單步驟，以本地 sudo／downloader／label API stub 模擬有舊版、首次、Poppler 安裝失敗，以及仿單步驟自己 exit 1，核對 warning、summary、持久化狀態與規定原始 bytes。另用真實 release／manifest／Node builder 測試失敗傳遞、保留舊版、首次不輸出空規定、舊版缺新章、狀態雜湊及成功後清錯誤。沒有執行 GitHub 或真實下載。

工具檢查（離線，pass）：

```sh
python3 -m unittest discover -s tests -p 'test_nhi_status.py'
# 5 tests, OK
python3 -m unittest discover -s tests -p 'test_workflow_guards.py'
# 11 tests, OK
python3 -m unittest discover -s tests -p 'test_*.py'
# 155 tests in 3.758s, OK
node --test tests/*.test.mjs
# 29 passed, 0 failed，約 1.28 秒
node scripts/build-lookup.mjs --input tests/fixtures/lookup-sample.json --input tests/fixtures/structured-real-sample.json --nhi-rules tests/fixtures/nhi/rules.json --output site
# exit 0，5 張藥證、56 個仿單章節，catalog 812 bytes
node scripts/prepare-e2e.mjs
# exit 0，114 張藥證、5,506 個仿單章節，catalog 16,114 bytes
node --check scripts/build-lookup.mjs
node --check web/app.js
node --check web/nhi-data.js
node --check tests/e2e/search.spec.mjs
# 全部 exit 0
node node_modules/@playwright/test/cli.js test --list
# 24 tests，只確認可載入
```

- 另以 PyYAML BaseLoader 解析 3 份 workflow，替換 GitHub expressions 後以 bash -n 檢查 37 段 run script，全部 pass；只做語法檢查，未執行 Actions／apt／官方下載。
- 工具檢查受阻：`node node_modules/@playwright/test/cli.js test` exit 1，server 於 `127.0.0.1:4173` 的 socket.bind 得 `PermissionError: [Errno 1] Operation not permitted`，尚未啟動 Chromium。24 項未實跑；新增 E2E 的舊版警告／首次尚未取得、正常仿單、無額外規定請求與 1280／320／360px 無橫捲，都尚未取得本輪瀏覽器通過證據。沒有繞過限制，視覺及使用者驗收未完成。
- 自己檢查：開工副本比對；仿單 sync step 及原驗證／提交／排程發布 gates 保留，變更只限健保分支及必要資料傳遞。`update_from_official.py` 與已驗證條文寫入程式不變；沒有覆寫失敗版 rules 的路徑。README 說明綠色 job 不代表健保成功，相關 API／部署／資料分支文件同步更新。
- 未完成／下一步：協調者在允許本機 server 的環境重跑 README 五個離線命令與新前端警告測試；再於授權環境測一次健保來源失敗但仿單成功的 Actions／data-state／發布，確認公開狀態與畫面。所有來源變更未提交，由 Claude 審閱及提交。

### 2026-12-02：C-043 條件清單與合成資料 ATC 修正

- Checkpoint：接續 C-042，先讀 AGENTS、README、PROGRESS、相關開發紀錄及現有 label-text／NHI／E2E。機器 air；分支依使用者提供 `air/nhi-merge`。未讀寫 `.git`、commit／push／部署／連網或呼叫 TFDA，未修改來源專案；開工來源副本及 SHA-256 清單在 `/tmp/tfda-c043-before`，保留前輪與使用者變更。
- 協調者驗收：使用者回報前版 Python 149、Node 23、build 通過；本機 Playwright 21 項有 1 項 q 單筆測試失敗。這是協調者提供的結果，與本輪沙箱工具結果分開記錄。
- 根因工具證據：直接讀前版 `output/e2e/site/data/catalog.json`，以真實 `lookup` 逐一檢查原測試的五個 q。`測試藥證字第000001號`、`甲測試錠`、`ａｌｐｈａ ｔｅｓｔ`、`a000000001` 皆只命中第一張；`ａ０１ａａ０１` 命中第一／第四張。catalog 顯示兩張都有 ATC `A01AA01`，來自 prepare-e2e 把第一張 nhi_items 整筆 spread 給第四張。程式只索引藥品基本名、成分、代碼與 ATC，沒有把 NHI item names 索引進去。屬 fixture 汙染，非查詢邏輯損壞。
- 最小修正：prepare-e2e 新增的健保品項改為明列 `code`／`benefit_chapter`，不複製原品項其他欄位。新增 Node 整合回歸重建實際 E2E catalog，確認五個 q 都只命中原藥證、第四張仍有兩碼但無不相關 ATC。原 q 測試的輸入與期待逐字不變，`web/lookup.js` 未修改。
- 新功能：`web/nhi-checklist.js` 共用 `web/label-text.js` 的編號邊界判斷；只用 source offsets／slice，辨識 `1.`／`1．`、`(1)`、`（1）`、`①` 至 `⑳`、`一、` 等。小數劑量、`1.1`／`第3.2節`、內文參照不切；只有原始編號才有 checkbox，前言及無編號章節完整保留。句子以原文句末標點／Word 換行作範圍，含事前審查或事前審核的原句加 mark，並在章節標頭列出原句與「需事前審查」。未判斷例外或給付資格；標籤僅依原文出現關鍵字。
- 勾選狀態：只用新建 checkbox 的 DOM checked 狀態，初始 false、autocomplete off；沒有 storage、後端或傳送。頁面有指定註記。E2E 以合成條文 route 驗證 5 種編號、原文 textContent 逐字一致、標籤及 3 段標示、勾選、重新整理清除、阻擋 localStorage／sessionStorage／IndexedDB 存取，並檢查 1280／320／360／390px 寬度；另驗證無清單仍保留全文及事前審核標示。這些為新增測試內容，本輪尚無瀏覽器執行通過證據。

工具檢查（離線，pass）：

```sh
node --test tests/nhi-checklist.test.mjs
# 4 passed, 0 failed
python3 -m unittest discover -s tests -p 'test_*.py'
# 149 tests in 2.665s, OK
node --test tests/*.test.mjs
# 28 passed, 0 failed，約 1.22 秒
node scripts/build-lookup.mjs --input tests/fixtures/lookup-sample.json --input tests/fixtures/structured-real-sample.json --nhi-rules tests/fixtures/nhi/rules.json --output site
# exit 0，5 張藥證、56 個仿單章節；catalog 812 bytes
node scripts/prepare-e2e.mjs
# exit 0，114 張藥證、5,506 個仿單章節；catalog 16,114 bytes
node --check web/app.js
node --check web/nhi-checklist.js
node --check web/label-text.js
node --check tests/e2e/search.spec.mjs
# 全部 exit 0
node node_modules/@playwright/test/cli.js test --list
# 23 tests，僅證明可以載入
```

- 工具檢查受阻：`node node_modules/@playwright/test/cli.js test` exit 1，本機 server 的 `127.0.0.1:4173` 綁定被沙箱拒絕 `PermissionError: [Errno 1] Operation not permitted`，Chromium 未啟動，23 項未執行。未繞過沙箱；手機橫捲、勾選／重整、console 及視覺／使用者驗收仍未驗證。沒有以單元測試冒充完整瀏覽器通過。
- 自己檢查：開工副本對照確認原 q 測試及 query logic 未變，既有編號邊界只是抽成共用函式；原仿單分段測試全保留。正式條文 JSON 與資料管線不變，新增條文 fixture 只供 E2E 本機回應測試。未建立儲存或送出資料的行為。
- 本輪來源檔：scripts/prepare-e2e.mjs；web/{app.js,label-text.js,styles.css,nhi-checklist.js}；tests/{lookup-build.test.mjs,nhi-checklist.test.mjs,e2e/search.spec.mjs,fixtures/nhi/checklist.txt}；README、CHANGELOG、PROGRESS、本紀錄。全部未提交。
- 下一步：協調者於可開本機 server 的環境重跑 README 全套，確認原 q 測試與兩項新 E2E，人工驗收寬／窄版；正式 NHI 來源／容量與提交仍接續 C-042，由維護者處理。

### 2026-12-02：C-042 健保規定與仿單同頁

- Checkpoint：接續 C-041，讀取 AGENTS、README、PROGRESS、開發紀錄與既有移植材料。`~/.machine-role` 為 air；工作分支依使用者提供的 `air/nhi-merge`。依明確限制未讀寫 `.git`、fetch／pull／切分支／commit／push，沒有部署、TFDA API 或官方檔案下載，也未修改來源專案。以 `/tmp/tfda-c042-before` 的允許來源副本及 SHA-256 清單比對；保留開工前使用者既有變更。
- 可驗證成果：藥品目錄取出全部健保碼，一份健保 index 取得章號，另一份 rules 取得去重原文。正文不進 `catalog.json`。頁面保留仿單目錄與捷徑，健保區有各碼章號、原文、規定日期、擷取日期與官方入口；無章號明示指定文字，無仿單也顯示健保區。既有健保跳轉改頁內 anchor。桌機用等寬兩欄、800px 以下上下排列。
- 移植：來源 `LCCtaiwan/chemodrugstable-query@3d4f4e3`，同作者、本輪明確授權；範圍與署名見 `docs/nhi-port.md`。刪除另一套 TFDA／健保清單抓取、舊 HTML 建置、模板、參考 workflow 與原 `tests/nhi_port`。保留並改寫 Word 解析、完整下載、PDF 頁數／日期檢查與版本防倒退；只讀本專案舊規定 JSON，不讀舊站版本。
- 更新保護：每日九來源預檢後、TFDA 仿單請求前執行健保更新。官方 host 加入 `www.nhi.gov.tw`，下載與轉址均驗證 host／HTTPS；規定檔上限 64 MiB。Word／PDF 至少 2 MB、PDF 至少 300 頁；Word 文字至少 500,000 字元、至少 100 章。精確辨識章號，不以 1.1 配 1.10、不猜父章；重複／缺章停止。PDF 日期不得新於 Word、版本不得倒退、同版來源 SHA 不得改變；章數／文字下降超過 10% 停止。與既有品項檔章號交叉核對。失敗 exit 1 並留下 status 及原因，單一 JSON 原子寫入；refresh 失敗不 commit，正式站保留上一版。
- 保存與發布：data-state `nhi/rules.json` 納入既有容量、hash、原子整批提交；正式 release 必填已驗證來源，將 Word 版本日期／來源 meta 寫到 release 身分證。公開兩檔只保留必要對照及被用到的章節；讀取錯誤、版本不一致或缺章顯示錯誤，不當作無限制。沒有規定來源的離線測試建置明示 `available:false`，正式發布不接受。

工具檢查（離線，pass）：

```sh
python3 -m unittest discover -s tests -p 'test_nhi_rules.py'
# 初輪 9 tests, OK；後續新增 3 項納入全套
python3 -m unittest discover -s tests -p 'test_*.py'
# 初輪 146；最後 149 tests in 2.677s, OK
node --test tests/*.test.mjs
# 23 passed, 0 failed；最後 985ms
node scripts/build-lookup.mjs --input tests/fixtures/lookup-sample.json --input tests/fixtures/structured-real-sample.json --nhi-rules tests/fixtures/nhi/rules.json --output site
# exit 0，5 張藥證，56 個仿單章節；catalog 812 bytes
node scripts/prepare-e2e.mjs
# exit 0，114 張藥證、5,506 個仿單章節；catalog 16,123 bytes
node --check web/app.js
node --check web/nhi-data.js
node --check tests/e2e/search.spec.mjs
# 全部 exit 0
node node_modules/@playwright/test/cli.js test --list
# 21 tests，可載入，不代表互動通過
```

- 另用本機 PyYAML BaseLoader 解析 3 份 workflow；GitHub expressions 以 placeholder 取代後，38 個 run block 的 `bash -n` 全數通過，沒有執行 workflow shell 或官方下載。
- 工具檢查受阻：`node node_modules/@playwright/test/cli.js test` exit 1；webServer 在 `127.0.0.1:4173` 的 `socket.bind` 回 `PermissionError: [Errno 1] Operation not permitted`。21 項尚未進入 Chromium，無視覺、手機橫捲或 console 通過證據。沒有繞過沙箱。使用者驗收亦未進行。
- 工具容量：README fixture `data/nhi/index.json` 595 bytes、`rules.json` 743 bytes；E2E fixture 分別 865、743 bytes。條文只 1 個被引用章節，皆為合成測試資料，不能代表全臺容量或正式章節解析品質。正式資料需首次授權更新後量測。
- 自己檢查：比對開工來源副本，確認未修改其他專案；檢視兩個 workflow 的失敗停止／partial-progress 條件，健保失敗不會進入整批提交。既有 `.gitignore` 已涵蓋 node_modules、output、test-results、__pycache__，只補 `.part`。交接候選只列在 `docs/handover-cleanup.md`，沒有刪除歷史專案資料或分支。
- 未完成／接續：Claude 在允許 server 的環境重跑 README 五個命令及人工寬／窄版驗收；授權後首次正式健保下載核對整份連結／Word 與 PDF 日期／章號／容量，再依既有發布流程處理。所有來源修改保持未提交，由 Claude commit。

### 2026-12-01：C-041 超量單日回應與回補續跑

- Checkpoint：接續 C-039 失敗日處理及 C-040 XML 清理。使用者回報 2026-04-06 的 Content-Length 超過原 64 MiB 上限；本輪未取得完整回應或重查 API。機器 air，開工分支 `air/oversize-day`、工作樹乾淨。
- 最小修改：上限改為 256 MiB，宣告長度、讀取長度、parse_xml 三處改拋出 `ResponseTooLargeError(APIResponseError)`，錯誤文字從常數換算 MiB。逐日協調器將它視為不可重試，立即包裝 `UnretrievableDayError`，沿既有失敗日、連敗限制及 pending_per_license 流程處理；workflow 同步說明上限。
- 工具檢查 pass：`PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests`，137／137（2.572 秒），環境變數僅阻止寫 pycache。測試確認宣告長度超量不讀取／不重試、讀取與解析超量分類正確；假 fetch 在 2026-04-06 超量僅呼叫一次，04-07 成功並完成回補，失敗日 attempts=1、下載者保留 downloaded、未取得者為 pending_per_license。
- 自己檢查：審閱 `git diff`，變更限於兩份程式、workflow、兩份測試及專案要求的三份紀錄；`git diff --check` 通過。
- 限制與接續：`git fetch origin` 因沙箱無法寫入共用 Git 目錄的 FETCH_HEAD 而失敗，未更新遠端資訊；依要求未 commit，亦未 push／部署。正式 TFDA／Actions 續跑與使用者驗收未驗證，由維護者審查後在授權環境重跑原案例。

### 2026-12-01：C-040 XML 非法字元清理

- 依使用者提供的 Actions run 46481674925（2022-08-01、約 5.8 MB、`&#x1;`）修正；四個指定檔案均先以唯讀 `git show origin/main:<path>` 比對，與目標 `47ef2af` 相同。機器 air；未修改 `.git`、切分支、提交或連網。
- 解析前只移除 XML 1.0 不允許的十進位／十六進位數字參照（含大小寫與前導零）及指定原始控制字元；有效參照與其他 bytes 保留，UTF-16 不誤刪編碼中的 NUL。解析結果與 CLI 摘要新增 `invalid_xml_chars_removed` 計數，可由當日 query 對應；DTD／實體拒絕及清理前 64 MiB 上限保留。
- 工具檢查 pass：`PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -p 'test_inserts_structured.py'`，23／23；`PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -p 'test_*.py'`，135／135（2.903 秒）。涵蓋真實片段與 `&nbsp;` 文字、合法邊界參照、原始控制字元、計數、UTF-16 及既有 DTD／實體攻擊；環境變數僅阻止寫 pycache。
- 自己檢查：與 origin/main 開工副本比對，只有指定四檔的本輪差異。全部保持未提交；使用者驗收與正式 Actions 重跑未驗證，未取得完整當日回應。

### 2026-09-15：專案規格確認

- 確認專案名稱、使用者、輸入、輸出、第一版範圍、不納入項目與成功證據。
- 確認新專案位置為 `/Users/lcc/Desktop/PGY許願池/tfda-label-search`。
- 建立 `SPEC.md`，並補充「噁心、懷孕、腎功能不全」只是驗收範例。
- 建立專案文件骨架；功能程式尚未開始移植。

### 2026-09-15：C-002 小型 Pagefind 概念驗證

- 完成來源檔案盤點，先移植結構化仿單解析與官方來源驗證；未帶入 Supabase／PGroonga。
- Pagefind 以「一個仿單章節一筆記錄」建索引。第一次瀏覽器測試發現同一藥品的章節共用官方網址時會被合併，已改成每章使用唯一索引網址，官方網址另以受控 metadata 保存。
- 索引輸出只包含清理後純文字，不保存內嵌圖片或 Base64 內容。
- 同義詞檔目前為空；只有人工審查並標示 `reviewed: true` 的詞組才會生效。

### 2026-09-15：C-003 靜態 release 與健保連接

- 以有效藥證清單作分母，將九組官方來源快照與結構化仿單整理成不可變 release。
- 健保碼只在官方健保品項 URL 的 `licId` 能唯一對上有效藥證時自動連接；缺少、找不到或多重對應都不猜測。
- 尚無結構化文字的有效藥證仍可由藥名、成分或健保碼找到，但清楚標示為 metadata-only。
- 第一次健保碼畫面測試發現 metadata 放在每個章節會產生 50 筆同藥結果，已拆成每藥一筆 metadata record，章節索引只保存章節文字。
- `active.json` 只在候選 release 完成所有驗證後原子切換；測試確認涵蓋率失敗不改動舊指標。

### 2026-09-15：C-004 官方來源與續傳更新

- 讀取並目視核對 TFDA 2025 年 9 月「藥品電子仿單交換格式」服務位址、參數、10 日日期上限與 XML 欄位表。
- 官方文件沒有寫出請求速率，因此程式採每 2 秒一次、每批 100 張的保守預設，但不把這個預設宣稱為官方允許值。
- 初次建庫按有效藥證逐筆續傳；查無結構化文件不是錯誤，但 30 日後會重查。
- 日後更新改用 10 日日期視窗；失敗會保存錯誤與原游標，下次從相同視窗重試。
- 九個官方批次檔必須一起成功才切換 snapshot，避免新舊來源混用。

### 2026-09-15：C-005 容量優化與分批結果

- 第一輪以每章一筆 Pagefind 記錄測 1,000 份、50,000 章，網站達 217 MB、52,242 個檔案、建置 78.83 秒，因此判定不通過。
- 改成每份仿單一筆候選索引；瀏覽器只載入候選文件 JSON，再用原文逐章執行 AND、OR、NOT 與人工審查同義詞比對。這個決定取代 C-002 的每章索引設計。
- 1,000 份壓縮後為 21 MB、5.84 秒；5,000 份為 100 MB、29.24 秒。
- 5,000 份本機 Chromium 第一次常見詞查詢 864 ms、重複查詢 191 ms、單一藥品 724 ms；主控台沒有錯誤或警告。
- 結果每次載入 50 筆；瀏覽器測試確認可由 50 筆增加至 100 筆。
- 容量資料是從一份真實結構樣本複製的合成資料，只能證明容量與基本速度，不能證明全臺涵蓋率或真實搜尋品質。

### 2026-09-15：C-006 真實瀏覽器 CI 與精確藥品目錄

- CI 新增 Playwright Chromium，使用 110 份合成容量資料加 3 份查詢樣本，自動測任意短詞、AND／OR／NOT、測試專用 reviewed 同義詞、50→100 筆、完整藥證、去重及手機寬度。
- 第一輪測試沒有把資料量造到 100 筆，屬於測試預期錯誤；修正後又發現完整合成藥證會被 Pagefind 中文切詞漏掉，這是實際功能錯誤。
- 建置時新增 `data/catalog.json`，先對藥名、藥證、成分與健保碼做正規化後的字面精確比對，再與 Pagefind 全文候選合併。
- 第二輪發現目錄與 Pagefind 同時命中時會顯示兩張卡；統一 `record_id` 後，自動與 5,000 份瀏覽器測試都只顯示一張。
- 加入目錄後的最終 5,000 份網站為 103 MB、建置 36.14 秒；第一次常見詞 1,115 ms、重複查詢 282 ms、單一藥品 1,023 ms。

### 2026-09-15：C-007 GitHub 免費資料續傳與主管核准

- 核對 GitHub 官方限制：Pages 站點 1 GB 限制下，103 MB 測試網站仍有空間；Actions cache 預設可能在 7 日未使用後移除，不可當權威資料；environment required reviewer 可在公開 repository 的免費方案使用。
- 依使用者要求請 Claude Code 獨立審查。它否決 draft release 作為唯一 head，建議用 `data-state` Git 分支的 commit 作原子指標；這與本專案的失敗保留舊版要求一致，因此採用。
- `refresh-data.yml` 只手動執行，每次下載九來源並查最多 25／50／100 張；整批失敗不 commit，成功才 push `data-state`，且同一時間只允許一輪。
- `deploy-pages.yml` 與下載完全分離；重新驗證資料、跑 30 個 Python／Node 與 4 個 Chromium 測試、通過 98% 結構化文字門檻後才產生 Pages artifact。
- 部署預設上鎖：`SUPERVISOR_APPROVAL_CONFIGURED` 未設為 `true` 時明確失敗；設為 true 前必須先在 `github-pages` environment 建立主管 required reviewer。
- 結構化文件改按證別前兩碼分片，避免 `data-state` 單一資料夾超過建議寬度。API 暫時錯誤支援最長 60 秒 `Retry-After`，仍失敗就保留舊 commit。

### 2026-09-15：C-008 離線發布演練與完成度稽核

- 新整合測試用九個官方格式 fixture 建 snapshot，依兩張藥證取得結構化 XML，產生完整 `data-state` manifest，再以 100% fixture 門檻建立 Pages 候選版；確認候選版不會自行建立 active 指標。
- 英文 `Nausea` 已納入 Chromium 測試；網站頁尾會顯示資料日期、份數與由輸入 SHA-256 組成的 12 碼指紋。
- 新增 localhost-only Playwright/CDP 量測工具。5,000 份、390×844 下，常見詞 536 ms、JS heap 增加 8.38 MiB、傳輸 4.33 MiB；完整藥證 221 ms、增加 6.61 MiB、傳輸 3.62 MiB。
- 建立 `docs/completion-audit.md`，逐項確認 Goal；真實代表性仿單、遠端 environment、正式小批、授權文字及正式回滾仍不得視為完成。

### 2026-09-15：C-009 資料分支容量保護

- 逐一對九個官方來源做 HTTP 標頭檢查，沒有下載檔案本文。來源皆可回應，但沒有提供可據以證明檔案大小的 `Content-Length`；健保端點不接受 HEAD，這些結果不能代替正式小批。
- `refresh-data.yml` 只把 `raw/` 與 snapshot manifest 移入 `data-state`，normalized 只存在於當次 runner，可由 raw 重建。
- `state_manifest.py` 會重建有效藥證清單，再檢查所有預備提交檔案；任何單檔超過內部 95 MiB 緩衝線就失敗，舊 commit 不受影響。
- manifest 額外記錄 `file_count`、`total_bytes`、`largest_file` 與 `largest_file_bytes`，供主管判斷容量是否持續成長。
- 離線整合測試已改成 raw-only 狀態，另以縮小測試門檻確認超大檔案會被拒絕；32 個 Python／Node 測試與三份 workflow YAML 通過。

### 2026-09-15：C-010 公開發布依據與雙重授權鎖

- 核對政府資料開放授權條款、TFDA 全部藥品許可證資料集、TFDA 網站資料開放宣告、健保用藥品項資料集與 `liangRXdev/TFDA-drug-info-search` 正式來源。
- 建立 `docs/publication-rights.md` 與 `config/publication-policy.json`：純文字可發布，內嵌圖片、PDF 鏡像、機關標誌與另有特別聲明素材排除。
- 目前沒有複製第三方程式；未來若改為 `consent_verified`，檢查器會要求同意紀錄、必要署名及實際檔案清單。
- 網站頁尾補齊 TFDA、健保署、資料名稱／版本與政府資料開放授權連結，Chromium 直接驗證使用者看得到。
- `release_preflight.py` 產生含政策與首頁 SHA-256 的 7 項稽核報告；授權核對超過一年或其他檢查缺一，就不產生可部署結果。
- 資料 workflow 新增 `TFDA_API_CALLS_AUTHORIZED` 鎖；部署 workflow 另需 `PUBLICATION_AUTHORIZED` 與既有主管 reviewer 鎖。
- 當時 39 個 Python、2 個 Node、5 個 Chromium 測試與三份 workflow YAML 通過。

### 2026-09-15：C-011 可追溯部署、正式網址 smoke 與回滾入口

- 靜態 release 在封存前寫入 `site/data/release.json`，包含 release ID、程式完整 SHA、資料完整 SHA、來源雜湊與涵蓋率；正式 release 缺少兩個 40 碼 SHA 會失敗。
- Pages workflow 新增 `app_ref`、`data_ref`；一般發布使用 branch，回滾填入上一個正常版本的完整 SHA，兩者都先解析並保存為不可變 commit。
- 新增 `verify-deployed.mjs`。部署後用 390×844 Chromium 開正式網址、核對 release ID 與兩個 SHA，從 catalog 選一張完整藥證搜尋，並要求主控台 0 錯誤。
- 本機 smoke 演練通過：`e2e-fixture`、查詢「測試藥證字第000001號」、1 筆結果、console 0、1.653 秒。
- 目前總計 40 個 Python、4 個 Node 與 5 個 Chromium 測試通過；三份 workflow YAML 可解析。

### 2026-09-15：C-012 初次建庫後的正式增量更新

- 稽核發現 `fetch_updates.py` 雖已存在，但 `refresh-data.yml` 只呼叫逐藥證建庫，完成後不會更新已下載的仿單；新增 `sync_structured.py` 並接入 workflow。
- `state.json` 新增 `initial_started_on`。最後一批初次資料先獨立 commit，下一輪才從建庫開始日以最多 10 日一窗補更新，避免兩種 API 請求無間隔相接。
- 日期游標只追到臺灣上一個完整日，避免白天先把今日標成完成；失敗保留原游標，更新狀態與文件都留在未 push 的 runner，遠端仍是上一個完整 commit。
- 增量模式不讓舊 `no_document` 的逐張重查阻塞日期窗；新藥證仍優先逐張補抓，日期回應有新文件時會把 `no_document` 提升為 `downloaded`。
- 舊日期回補會合併既有文件，只保留日期／版本較新的內容；新增自然版本排序測試，確認版本 10 大於版本 9。
- `data-state-manifest.json` 新增增量初始化、下一日期、落後天數及最後完成日；正式 Pages 建置要求游標存在且落後不超過 14 天。
- 目前總計 49 個 Python、4 個 Node 與 5 個 Chromium 測試通過；三份 workflow YAML 可解析。

### 2026-09-15：C-013 正式資料完整性與部署身分核對

- 完成 production-readiness 稽核，發現 data-state manifest 原本只重建 licenses，其他八個 raw 沒有在部署前與 snapshot 重新比對；改為九個來源全部重解析，逐一核對官方網址、SHA-256、原始筆數與整理筆數。
- 原本只用檔案總數判斷 downloaded 仿單是否齊全；改為逐一核對狀態中的藥證代碼、分片路徑、JSON 格式與內容藥證，並拒絕沒有對應 downloaded 狀態的額外 JSON。
- 靜態 release 新增 `official_snapshot_id` 與 `data_retrieved_at`；Pagefind 頁尾資料日期改用 snapshot 真正擷取時間，不再用部署建置時間。
- 部署 smoke 新增完整 app/data SHA 輸入與逐字比對；回滾時 checkout 被發布的 app SHA 執行檢查，避免用新版檢查器驗舊版網站。
- 依 GitHub 官方 repository release API 在 2026-09-15 核對 action 版本；三份 workflow 的官方 Actions 全部固定到完整 commit SHA，另有回歸測試禁止回到浮動 tag。
- 將規格指定的「腎功能不全」加入 Chromium 自動驗收；容量 fixture 會命中超過 50 筆，測試確認分批狀態與命中原文。
- 本機更新後 smoke 通過：`e2e-fixture`、app/data SHA 完全相符、完整藥證 1 筆、390×844、console 0、1.000 秒。
- `npm audit --audit-level=high --package-lock-only` 回報 0 個已知漏洞。
- 目前總計 54 個 Python、4 個 Node 與 5 個 Chromium 測試通過；三份 workflow YAML 可解析。

### 2026-09-15：C-014 小批建庫流量與逐次授權保護

- 稽核發現 `refresh-data.yml` 雖然文件要求第一次 25 張，畫面預設卻是 100 張；已將預設改為 25，保留 50／100 但必須由負責人另外決定。
- 原流程每次補一小批結構化仿單都重新下載九個批次來源；若以 25 張建立大量藥證會造成大量重複下載。新增 `official_source_mode`，平常預設 `reuse_existing`，第一次或確實要更新批次資料才用 `refresh_all_nine`。
- 第一次沒有 `data-state` 卻選沿用時會立即失敗；已用暫存 Git 專案確認 `git switch --orphan` 會得到零追蹤檔與乾淨工作樹。
- 長期 repository variable 之外，新增每次 workflow 都必須勾選的 `authorization_ack`，避免一次授權被默認為永久同意所有後續 API 執行。
- 已核對 GitHub 官方 workflow 文件：`inputs` context 會保留 boolean 型別，因此以 `inputs.authorization_ack != true` 判斷勾選狀態。
- 新增 `validate_official_snapshot.py`；不論 snapshot 是沿用或剛下載，都在 `sync_structured.py` 前重新核對九來源。測試確認竄改健保 raw 時會在仿單 API 前停止。
- 目前總計 56 個 Python、4 個 Node 與 5 個 Chromium 測試通過；三份 workflow YAML 可解析。

### 2026-09-15：C-015 官方 PDF／圖片備援連結

- 規格稽核發現 `static_release.py` 已把 TFDA 清冊的 `pdf_urls` 加到文件，但 `build-pagefind.mjs` 沒有複製該欄位，前端也沒有顯示，因此原先「有 PDF 備援」只存在中間資料、使用者實際看不到。
- Pagefind 建置現在保存去重後的 `pdf_urls`，並只接受無帳密、標準 HTTPS 埠且主機為 `mcp.fda.gov.tw` 的網址；非 TFDA 網域會讓建置失敗。
- 結果卡加入官方仿單檔案連結，仍保留官方電子仿單入口；只連回官方站，不下載、嵌入或公開鏡像 PDF／圖片。
- 測試 fixture 新增一張 metadata-only 藥品。Chromium 以藥名找到唯一結果，確認顯示「尚無結構化電子仿單文字」與正確官方檔案網址。
- Playwright CLI 技能的 wrapper 在取得套件時無輸出卡住約 50 秒，已中止且未做全域安裝；額外 CLI 截圖未執行。專案既有 `@playwright/test` Chromium 六項操作驗收已實際通過。
- 目前總計 56 個 Python、5 個 Node 與 6 個 Chromium 測試通過。

### 2026-09-15：C-016 公開資料涵蓋與缺件摘要

- 完成度稽核發現 release 原本只報告結構化涵蓋率；主管與網站使用者無法分辨 metadata-only 藥證有沒有官方備援檔案。
- Pagefind 建置新增 `site/data/coverage.json`，每張資料互斥分成有可搜尋文字、只有官方檔案連結、文字與檔案皆無；另記錄具有檔案的文件數與去重後連結總數。
- 前端同時讀取 manifest 與 coverage；schema、文件總數或三類加總不一致時顯示「無法讀取／請勿假設資料完整」，不展示看似正常的數字。
- release 稽核的 `coverage.json` 同步加入 metadata-only 有／無檔案、具有官方檔案的藥證數與連結總數，供主管核准時比較。
- 不依網址副檔名猜測 PDF 或圖片；正式小批取得實際檔案前，只能證明有通往 TFDA 的官方檔案連結。
- 正式部署 smoke 新增三方比對：公開 `coverage.json`、藥品目錄及核准 release 涵蓋數任一不一致就失敗。
- 本機完整 smoke 通過：114 份目錄、113 份可搜尋文字、1 份只有官方檔案、0 份兩者皆無；完整藥證搜尋 1 筆，390×844，console 0。
- 完整驗收通過：56 個 Python、6 個 Node、6 個 Chromium 與三份 workflow YAML。

### 2026-09-15：C-017 人工同義詞審查門檻

- 稽核發現前端雖只使用 `reviewed: true`，但建置原本直接複製整份設定；缺少審查人、日期、格式錯誤或未審查草稿都可能被公開，且不一定讓建置失敗。
- 新增 `validate-synonyms.mjs`。每組 2–20 詞、每詞 2–80 字元且不可含查詢分隔符；NFKC 與英文大小寫正規化後拒絕同組重複及跨核准群組衝突。
- 核准群組必須有 `reviewed: true`、審查人／角色及真實日曆日期；建置輸出只保留核准群組，未核准草稿不會出現在 `site/data/synonyms.json`。
- 修正瀏覽器同義詞索引未正規化的問題；測試詞 `Queasiness` 由使用者輸入小寫 `queasiness` 時仍可找到含 `Nausea` 的唯一章節。
- `npm test` 會先驗證正式 `config/synonyms.json`；目前正式核准群組為 0，不把自動測試詞放進成品。
- Pages 的 `release-audit` 附件新增實際公開的 `synonyms.json`，主管可在核准前核對審查欄位。另新增 `docs/synonyms.md` 操作說明。
- 完整驗收待最後重跑；針對性驗證已通過 3 個同義詞單元、2 個 Pagefind 建置與 6 個 Chromium 情境。

### 2026-09-15：C-018 可分享網址與跨站查詢契約

- 規格要求 ChemoDrugStable 可用網址把藥名、藥證或健保碼帶到新網站，但前端原本只讀取未測試的 `q`，不支援 OR／NOT，也不會在手動搜尋後留下可分享網址。
- 標準參數定為 `q`（AND）、`any`（OR）、`exclude`（NOT）；仍讀取舊草稿 `all`／`not`，第一次自動搜尋後以 `history.replaceState` 轉成標準網址。
- 手動查詢通過驗證後，三欄內容會正規化成網址參數；空查詢會清除參數，無效或過大的查詢不覆蓋上一個有效分享網址。
- 每詞限制 2–80 字元，三欄合計最多 10 詞，HTML 輸入另設 500 字元上限，避免外部深連結讓手機執行不合理的大量 Pagefind 查詢。
- Chromium 直接開啟 `?q=<完整藥證>` 得到唯一資料卡，驗證 AND／OR／NOT 分享參數、11 詞與 81 字元拒絕，以及 `all`／`not` 相容轉換。
- 新增 `docs/integration.md`，保留 ChemoDrugStable 的隔離邊界；正式 Pages 網址確定與另行授權前不修改舊專案。
- 正式部署 smoke 也改為重新開啟 `?q=<完整藥證>`，直接驗證 Pages 子路徑、AND 欄帶入及自動搜尋，不再以手動填表代替深連結證據。
- localhost 完整 smoke 實際通過：`q` 深連結帶入「測試藥證字第000001號」、結果 1 筆、114 份涵蓋一致、390×844、console 0、`ready: true`。
- 目前 65 個 Python／Node 與 7 個 Chromium 測試通過；完整驗收與 workflow YAML 於提交前重跑。

### 2026-09-15：C-019 TFDA 其他官方資料關聯

- 稽核發現 release 雖有回收、安全警示、風險管理與短缺的 `event_types`，但網站完全沒有呈現；若直接把事件文字加入全文搜尋，又會讓使用者誤以為它是仿單命中。
- 靜態 release 現在保留事件類型、日期、標題、狀態及資料集來源；Pagefind 建置只接受五種已知類型、真實 `YYYY-MM-DD` 日期與精確 `https://data.fda.gov.tw` 網域。
- 結果卡新增折疊區塊，明示這是資料版本日期以前的歷史官方關聯，不代表目前仍在回收、警示、風險管理或短缺；連結文字明確稱為「TFDA 資料集來源」。
- 事件文字不放入 Pagefind 或前端仿單文字比對，因此輸入「回收」不會把事件標題冒充為仿單命中。
- 發布政策新增九個資料集的精確清單；缺少已審查資料集或混入未審查來源時，preflight 失敗。
- 完整驗收通過：57 個 Python、10 個 Node、8 個 Chromium 與三份 workflow YAML。

### 2026-09-15：C-020 健保詳細資料與現況邊界

- 完成度稽核發現健保正規化資料已有支付價、有效日期、規格、劑型、藥商及官方連結，但靜態 release 只保留健保碼、ATC 與給付章節，網站無法讓使用者核對完整來源紀錄。
- release 與 Pagefind 文件現在保留上述欄位；結果卡以折疊區塊顯示，空白迄日寫成「未載明迄日」，不推論永久有效。
- 畫面明示這是資料版本日期以前的健保紀錄，不代表目前仍給付、支付價仍相同或適用個別情況。
- 建置只接受有效日曆日期且起日不得晚於迄日；官方藥品資料網址限 `lmspiq.fda.gov.tw`，給付規定網址限 `info.nhi.gov.tw`，前端再做一次相同白名單檢查。
- 完整驗收通過：57 個 Python、11 個 Node、9 個 Chromium 與三份 workflow YAML。

### 2026-09-15：C-021 上線後資料過期警告

- 安全稽核發現正式部署只在建置時阻擋增量落後；網站若之後停止更新，舊頁面仍會留在線上，而且頁尾原本在缺少 `data_retrieved_at` 時會用較新的 `built_at` 代替，可能讓舊資料看起來是新的。
- 頁面現在每次開啟都依臺灣日期計算官方資料年齡；超過 14 天會在搜尋表單前顯示紅色警告與實際天數。
- 日期缺少、無效或晚於今天時顯示不可確認警告；頁尾只接受官方資料取得日，不再以網站建置日替代。
- Chromium 固定時鐘到 2026-10-01，確認 2026-09-15 資料顯示 16 天未更新；再攔截 manifest 移除官方日期、留下新建置日期，確認仍顯示「日期未提供」。
- 完整驗收通過：57 個 Python、11 個 Node、10 個 Chromium 與三份 workflow YAML。

### 2026-09-15：C-022 九來源 snapshot 發布年齡門檻

- 稽核發現部署只用 `--max-incremental-lag-days 14` 檢查結構化仿單更新，卻可沿用很舊的藥證、成分、健保與安全資料 snapshot；C-021 的網站警告無法阻止主管核准舊候選版。
- 新增依 `Asia/Taipei` 日曆計算的 `official_snapshot_age_days`；允許跨時區的一日邊界，但超過一天的未來日期視為錯誤。
- `state_manifest.py` 與 `static_release.py` 都接受 `--max-official-snapshot-age-days`，Pages workflow 在兩處固定傳入 14，形成兩層拒絕。
- `verified-data-state.json` 與 release manifest 都留下實際 snapshot 年齡，主管可和增量落後天數分開核對。
- 測試確認 UTC 9 月 1 日 16:30 會按臺灣 9 月 2 日計算，並確認 2020 年舊快照在 data-state 與 release 兩層都被拒絕。
- 完整驗收通過：58 個 Python、11 個 Node、10 個 Chromium 與三份 workflow YAML。

### 2026-09-15：C-023 仿單 API 前快照年齡預檢

- C-022 已阻止舊 snapshot 發布，但資料 workflow 沿用舊 snapshot 時，原本仍可能先執行本輪最多 25 張仿單同步，到了部署才發現九來源已過期，浪費官方服務請求。
- `validate_official_snapshot.py` 新增 `--max-age-days` 與報告欄位 `age_days`；超過門檻會明確要求重新下載九個官方來源。
- `refresh-data.yml` 在 `sync_structured.py` 前固定傳入 14 天，因此舊 snapshot 以零次仿單 API 呼叫停止；管理者改選 `refresh_all_nine` 後才繼續。
- 測試確認新 snapshot 回報 0 天、2020 年 snapshot 被拒絕，並以 workflow 文字順序證明年齡門檻早於仿單同步。
- 完整驗收通過：58 個 Python、11 個 Node、10 個 Chromium 與三份 workflow YAML。

### 2026-09-15：C-024 初次逐張與日期增量分開授權

- 授權稽核發現 workflow 的 `max_items=25` 只限制初次逐藥證查詢；初次完成後，同一流程會改用 10 日日期窗，而 TFDA 可以在單一回應中提供超過 25 份仿單。原本一個 `authorization_ack` 容易讓管理者誤以為整輪永遠不超過 25 份。
- workflow 將 `max_items` 明確改稱初次建庫上限，`max_update_windows` 說明回傳份數由 TFDA 決定，並新增預設關閉的 `incremental_authorization_ack`。
- `sync_structured.py` 新增獨立增量授權參數；初次完成且準備呼叫日期 API 時，未授權會在 fetch 前拋出清楚錯誤。
- 測試先完成初次建庫，再證明未授權時 `fetch_incremental` 為零次呼叫；傳入授權後才執行一個日期窗。部分初次建庫仍只受原本逐張授權控制。
- 完整驗收通過：58 個 Python、11 個 Node、10 個 Chromium 與三份 workflow YAML。

### 2026-09-15：C-025 官方仿單檔案小量抽查

- Goal 要求涵蓋報告區分可搜尋文字、PDF、圖片、只有連結與失敗；現有 release 能分出有無官方檔案連結，但不能只靠副檔名宣稱內容格式或可讀性。
- 新增 `probe_official_files.py`：讀取 release `documents.json`，只允許 TFDA MCP HTTPS 網址，最多抽查 100 個連結，每個只取前 64 KiB 且不保存內容。
- 報告保留 PDF 檔頭、圖片檔頭、HTML、未知與失敗，並明示檔頭抽查不能證明整份 PDF 完整可讀，也不能代表全量。
- 抽查需獨立的本輪授權；未授權時測試證明為零次 fetch。外站來源或外站轉址會在安全檢查時拒絕。
- 完整驗收通過：62 個 Python、11 個 Node、10 個 Chromium 與三份 workflow YAML。

### 2026-09-15：C-026 主管核准白話摘要

- 部署 workflow 原本會上傳 manifest、coverage、同義詞、publication preflight 與 data-state 預檢，但主管需要自己開五份 JSON 才能比對，交接時容易看錯版本或漏看缺件。
- 新增 `approval_summary.py`，在 environment 核准前交叉核對五份證據，整理 release、兩個完整 SHA、資料日期、14 天門檻、98% 涵蓋率、缺件、健保連接、正式同義詞、八項發布檢查及九來源雜湊。
- 數字、snapshot 或 commit 證據不一致，或資料過期、涵蓋不足、公開同義詞未核准時，摘要產生失敗並阻止進入 Pages artifact。
- 摘要會顯示在 Actions run summary，也會和五份原始證據一起保存 30 天；文字明確提醒主管仍須人工 Approve 或 Reject。
- 完整驗收通過：64 個 Python、11 個 Node、10 個 Chromium 與三份 workflow YAML。

### 2026-09-16：C-027 九來源與 25 張正式小批

- 使用者授權九項官方公開資料下載與最多 25 次逐藥證 API。本輪實際 25 次、無重試；日期增量、官方檔案抽查、GitHub 推送與部署均未執行。
- 九來源 snapshot `authorized-20260916-01` 全部通過；有效藥證 22,494 張。最大原始檔是健保品項 96,434,108 bytes，距離 95 MiB 保護線只剩 3,180,612 bytes。
- 25 次逐藥證結果為 7 份結構化仿單、18 筆無文件、0 失敗；這批集中在早期 `內衛成製` 藥品，不具全臺代表性。
- 第一次真實 release 安全失敗，原因是短缺資料的 `status` 有 917 字，超過原本 500 字上限。查核 1,669 筆官方事件後，將狀態硬上限改為 2,000 字，並加上 917 字接受、2,001 字拒絕測試。
- 真實搜尋發現 `懷孕 AND 噁心` 原本為 0：兩詞位於同一仿單不同章節，而前端逐章套用 AND。修正為先對整份仿單執行 AND／OR／NOT，再列出含任一正向詞的命中章節；測試亦把 AND 與 NOT 詞故意拆到不同章節。
- 結果狀態在同一仿單有多個章節時，改顯示「命中章節數＋仿單數」，避免把 4 個章節誤讀成 4 種藥。
- 真實健保資料會保留同碼的不同歷史期間；Pagefind metadata 摘要現在去重健保碼，詳細區仍顯示每期紀錄。測試 fixture 新增同碼兩期資料並固定取得日期，避免隔日測試漂移。
- 本機 v3 候選版含 22,494 張藥證、7 份全文，網站約 295 MiB、Pagefind 約 94 MiB。`噁心` 得 4 章／3 仿單；`懷孕` 得 6 仿單；`懷孕 AND 噁心` 得 7 章／3 仿單；完整藥證與健保碼各得唯一資料卡。390×844 與 console 0 通過。
- 這個候選版以 `--min-structured-coverage 0 --allow-small-fixtures` 建立，沒有 data Git SHA 與增量游標，只供本機驗證，不能部署。
- 完整驗收通過：64 個 Python、12 個 Node、10 個 Chromium、Python compileall、三份 workflow YAML 及 `git diff --check`。

## Verification Status

- 規格：使用者已確認。
- Python／Node：75 個測試通過（64 Python + 11 Node）。
- Node.js：Pagefind 建置、容量、部署 smoke 與同義詞共 11 個測試通過。
- 小型索引：4 份文件、54 個章節，整個靜態網站約 876 KB，其中 Pagefind 約 820 KB。
- 真實瀏覽器：`噁心` 3 筆、`懷孕` 2 筆、`腎功能不全` 2 筆；`懷孕 AND 噁心` 1 筆；`噁心 NOT 腹瀉` 2 筆；`腹瀉 OR 腎功能不全` 3 筆。
- 章節展開後會載入原文；桌機 1440×1000 與手機 390×844 版面通過目視檢查；主控台 0 錯誤。
- Release 瀏覽器驗證：健保碼 `A016162100` 只回 1 張正確藥品資料卡，並顯示成分、ATC、仿單版本及官方入口；主控台 0 錯誤。
- 合成容量驗證：1,000 份為 21 MB；最終 5,000 份為 103 MB；分批結果由 50 筆正確增加至 100 筆。
- 真實瀏覽器自動測試：10 個 Chromium 測試通過。
- 線上服務：未建立或修改。
- 既有 ChemoDrugStable：未修改。

## Recommended Next Step

由使用者決定新 GitHub repository 的擁有者、公開／私人設定與主管帳號；取得推送及第一次正式 25 張小批授權後，才建立遠端並驗證真實 workflow。官方仿單檔案抽查需要另一份本輪授權；TFDA 頻率確認前不增加批量或排程。

### 2026-11-24：C-028 僅使用結構化仿單（2026-11-25 接續驗證）

- 機器：air；分支：`air/structured-only`。接續使用者列出的九個未提交檔案；保留改動並完成本輪功能，未切分支、commit、push 或部署。審查與提交由 Claude 處理。
- 可驗證成果：仿單內容只接受 `GetDrugDoc`；metadata-only 藥證只有「食藥署仿單頁」連結，網址依完整許可證字號 URL 編碼產生。UI 拒絕檔案路徑、外站、非 HTTPS、憑證、額外路徑、查詢參數及片段。
- 發布與搜尋資料移除 `pdf_urls`、官方檔案連結及舊檔案涵蓋欄位；release 不輸出 `sources/pdf_catalog.json`。涵蓋只分有／無結構化仿單文字，只有標題而沒有內文時歸入缺件；舊連結不能改變分類，PDF 文字來源會被拒絕。
- InfoId 39 仍在九來源 snapshot 驗證與來源雜湊中，用於既有完整性／授權稽核；這個識別鍵不是檔案連結。歷史抽查器與其離線測試保留，未刪除舊工具；未有任何發布內容或涵蓋數依賴其結果。未改動結構化下載、初次批次、10 日增量、data-state、授權及主管核准流程；`?q=`、健保和安全資訊原有流程保留。
- 文件同步：README、SPEC、進度、來源／權利、release／部署、主管指南、移植清單、解析器說明及歷史抽查工具狀態；舊版變更紀錄與歷史小批數字仍保留原貌。

工具檢查（離線）：

```sh
node scripts/validate-synonyms.mjs config/synonyms.json
# 通過：正式 reviewed 同義詞 0 組、0 詞
node --test tests/pagefind-build.test.mjs tests/capacity-fixture.test.mjs tests/deployed-smoke.test.mjs tests/synonyms.test.mjs
# 12 passed，0 failed
python3 -m unittest discover -s tests -p 'test_*.py' -v
# 66 passed，0 failed
node scripts/prepare-e2e.mjs
# 通過：114 筆（113 有結構化文字、1 尚無文字），純本機 fixture
node node_modules/@playwright/test/cli.js test --list
# 可列出 11 個 Chromium 測試；不代表已執行
node --check web/app.js
node --check tests/e2e/search.spec.mjs
git diff --check
# 通過
python3 tools/pipeline/static_release.py --release-id structured-only-c028 \
  --release-root output/structured-only-review \
  --source-dir tests/fixtures/pipeline_sources \
  --structured tests/fixtures/structured-real-sample.json \
  --app-revision aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa \
  --data-revision bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb \
  --min-structured-coverage 0.5 --allow-small-fixtures --activate
# 通過：2 張藥證、1 有結構化文字、1 尚無文字；這是測試 release，非正式發布
```

- 自己檢查：讀取 fixture release 的 JSON／JS／HTML，確認沒有 `pdf_urls`、`exportpdf`、`pdfcasefile`、`仿單圖檔連結` 或舊測試檔案網址；`sources/pdf_catalog.json` 不存在，九來源雜湊仍完整。單元測試也檢查舊欄位移除、來源限制、空文字分類、健保／安全資訊及候選版失敗保護。
- 限制／未驗證：`npm test` 在 npm 啟動時回報 `ERROR: SecItemCopyMatching failed -50` 並退出 139；使用暫存空白 npm 設定仍相同，未修改使用者設定。直接執行上述 npm 內含的三組命令通過，並未把它說成 npm 本身成功。
- Chromium：`node node_modules/@playwright/test/cli.js test` 在本機伺服器 bind 時被沙箱拒絕：`PermissionError: [Errno 1] Operation not permitted`。11 項瀏覽器測試未執行；新增離線外站阻擋、指定備援路徑拒絕案例，固定測試時間以避免 fixture 隨日期過期。視覺、互動與 console 狀態本輪未驗證，等待 Claude／使用者在允許本機伺服器的環境驗收。
- 相關交班讀取：`python3 ~/.claude/handovers/handover.py search tfda-label-search` 回報 `sqlite3.OperationalError: unable to open database file`，未另建資料庫；依使用者指定的未提交差異與本機紀錄接續。後續出現的 `docs/goal-2026-11-25-structured-first-run.md` 保留原樣，不把其中 GitHub 或五張 API 實測工作擴入本輪。
- 本輪沒有呼叫 TFDA、健保署或其他外部 API；未實測全量資料或正式網站。

### 2026-11-25：C-029 每日補齊、院內優先與分流發布（目標 9–12）

- 機器：air；分支：`air/structured-only`。先讀既有 C-028 checkpoint 與本輪目標；使用者既有 `docs/goal-2026-11-25-structured-first-run.md` 差異保留，未切分支、commit、push、設定 GitHub、部署或呼叫任何外部服務。Claude 負責審查及提交。
- 可驗證成果：手動有 5／25／50／100／500 張，預設 25。臺灣 10:23（`23 2 * * *`）排程固定 500 張、reuse_existing、一個增量窗，API／schedule variables 都為 true 才放行；缺少／超過既有 14 天 snapshot 才自動重抓九來源，其他格式或完整性錯誤仍停止。手動保留本輪勾選與獨立增量授權。初次與增量維持兩階段、2 秒間隔、Retry-After 及續傳。
- `FORMULARY_CSV_URL` 可選 Secret 只經環境傳給下載程序；UTF-8（含 BOM）CSV 在記憶體讀取，忽略停用列。依院內括號內商品名 token → 其餘英文成分名 token → 僅 ATC → 其他（2026-12-03 改藥名優先），同層穩定。採完整 token、不分大小寫、排除通用劑型詞。下載／格式失敗只給不含網址與原始例外的警告並回原順序；不落地 CSV、不保存比對欄位或明細，只列 tier 合計。
- 正式 workflow 移除 98% 下限，CLI 預設門檻改 0（可選離線試驗參數保留），保留完整性、九來源 SHA／筆數、14 天 snapshot、指定食藥署頁、無 PDF、權利／署名／同義詞等關卡。依使用者本輪明確選項 2：初次未完成可先發布而暫無增量游標；已有游標仍需驗證且最多落後 14 天，初次完成卻缺游標拒絕。續傳狀態一旦進過增量就留下旗標，後續游標遺失不可退回初次例外。已下載但空文字不計入 `structured_text_licenses`，讓 data-state 與公開 coverage 一致。
- 網頁維持 `coverage.json`，顯示「逐步補齊中：已有結構化仿單 X／有效藥證 Y（Z%）」及官方最後更新日；沒有內文仍只連指定 `im_detail_1/` 頁面。
- 成功 schedule refresh 產生只含 run ID／event／app/data SHA 的小型 provenance artifact。部署核對同 repository、預設分支、成功 schedule run 與兩個不可變 SHA，並讀當前 data-state 的最後核准紀錄；同 app SHA 才可走無 reviewer 的 `github-pages-auto`。首次、變更或缺少／損壞核准紀錄走原 `github-pages`，手動發布一律 reviewer；證據不符直接停止。兩道 publication variables 與 post-deploy smoke 保留。
- 只有 reviewer 部署與 smoke 都成功後，才用和 refresh 相同 concurrency，在最新 data-state 寫入 `approved-app.json`（完整 SHA、repository、environment、deployment run ID／attempt）。自動部署不寫此紀錄；可透過 Git commit 與 run 的 environment approval／smoke 追查。
- 操作文件已更新 README、SPEC、PROGRESS、CHANGELOG、deployment、supervisor-guide、static-releases、data-state-branch；沒有 `update-operations` 文件。精確四個 repository variables、可選 Secret、兩個 environment、本人 reviewer 不勾 Prevent self-review、五張→500張→首次核准及停用步驟見部署手冊。

工具檢查（全部離線）：

```sh
python3 -m unittest discover -s tests -p 'test_*.py'
# 83 passed，0 failed
node --test tests/*.test.mjs
# 12 passed，0 failed
node scripts/validate-synonyms.mjs config/synonyms.json
# reviewed 同義詞 0 組／0 詞，通過
node --check web/app.js
node --check tests/e2e/search.spec.mjs
python3 -m compileall -q tools/pipeline tests
git diff --check
# 通過
```

- YAML／shell 工具檢查：以本機 `yaml.BaseLoader` 解析三份 workflow；將 GitHub expression 替成 placeholder 後，34 個 run block 通過 `bash -n`。這不是 GitHub runner 或 expression 的線上驗收；未安裝／執行 actionlint。
- 測試證據：workflow 內實際授權 expression 的 32 組事件／API／排程／手動勾選組合；snapshot 缺少／0／14／15 天與未來日期；synthetic CSV 三層、停用、同層穩定、同 ATC 名稱關聯、完整 token、成分、未設／下載失敗／錯誤 CSV 回退、只處理 pending、紀錄與狀態不含測試私密 token；首次／手動／app SHA 變更仍需 review、fork／失敗／非預設分支／run 或 SHA 證據錯誤拒絕。
- 離線整合實際建立了「兩張有效藥證，初次只處理一張、全文 0%、一張尚未查、無游標」的候選網站與 preflight／主管摘要，確認可以發布且公開 coverage 為 0／2，沒有檔案備援。完整初次＋增量的原整合測試也通過；另外確認空白文字不灌水、已完成缺游標、既有游標遺失、初次未完但游標過期都被擋下。
- 自己檢查：審閱 workflow／pipeline 差異，院內 Secret 只在同步 step 的 env，沒有 CSV 落地、清單附件或 release 欄位；核准紀錄只在 reviewed deploy＋smoke 後的 job 寫入。原目標文件差異保留，未修改其他專案。
- 未驗證／待 Claude：83＋12 是工具離線結果，不代表 Chromium、視覺、console、GitHub schedule／workflow_run artifact、required reviewer、Pages 自動 environment、實際官方 API 或正式 smoke 已通過。未連網、未啟動本機伺服器；11 項 Chromium 本輪未執行（既有 sandbox 禁止 bind，且本輪限離線）。未重跑 npm，按使用者要求直接跑 Node；不宣稱 npm 本身通過。須 Claude 在可用環境驗收後提交，再照部署手冊配置與實測，使用者首次按核准。

### 2026-11-25：C-030 workflow context 有效性修正

- 機器 air、分支 `air/structured-only`；接續 C-029。依本輪限制未連網、切分支、commit、push 或部署；未讀取 GitHub run 45544611718。
- 無效原因：refresh 的 `jobs.refresh.env` 使用 `runner.temp`，該位置不允許 runner context。`SNAPSHOT_ID` 原本只用合法的 github context；本輪一併移到第一步，以 `$RUNNER_TEMP`、`$GITHUB_RUN_ID`、`$GITHUB_RUN_ATTEMPT` 寫入 `$GITHUB_ENV`，後續三個變數的名稱與值保持一致。
- 自己檢查三份 workflow：job env 的 github／vars／inputs、job if 的 github／vars／needs、job outputs 的 steps、environment name 的 needs 與 URL 的 steps、step env／run／with 的 runner／secrets／steps 等位置均可用。schedule 的數量／來源／增量授權都有事件分支，不依賴手動 inputs；deploy-pages／ci 未發現其他無效設定，未修改。
- 回歸測試實際執行第一步 shell（含空白暫存路徑），核對三個 GITHUB_ENV 值；掃描三份 workflow 的 job env／if，防止不允許的 context 再出現。
- 工具檢查：`python3 -m unittest discover -s tests -p 'test_*.py'`：85 passed；`node --test tests/*.test.mjs`：12 passed。以本機 PyYAML BaseLoader 解析三份 YAML；替換 expression 為 placeholder 後，35 個 run block 通過 `bash -n`；`git diff --check` 通過。
- 限制／未驗證：actionlint 不在 PATH 或常見安裝路徑，未安裝；context 可用性為離線人工審查，YAML／shell 檢查不等於 GitHub 驗收。本輪未做瀏覽器或使用者驗收；後續需在 GitHub 重跑確認 workflow 被接受。

### 2026-11-30：C-031 Pages artifact 保留 7 天

- 機器 air，接續 C-030；依本輪要求未讀寫 `.git`、切分支、commit、推送或部署。
- `deploy-pages.yml` 的 `actions/upload-pages-artifact` 加入 `retention-days: 7`，保留原 action SHA；部署手冊提醒上傳後 7 天內人工核准，逾期重新執行 **Build and approve TFDA Pages**。既有 workflow 測試只針對該上傳步驟檢查保留期限。
- 工具檢查（全部離線）：`python3 -m unittest discover -s tests -p 'test_*.py' -v`：85 passed；`node --test tests/*.test.mjs`：12 passed；`node scripts/validate-synonyms.mjs config/synonyms.json`：通過（0 組正式 reviewed 同義詞）。
- 自己檢查：以編輯前暫存副本核對本輪六個檔案差異；未更改其他 artifact 期限或核准政策。GitHub 人工核准、artifact 實際保存與 Pages 部署未驗證。

### 2026-11-30：C-032 查詢顯示版第 1、2 階段

- 接續 C-031 本機 checkpoint；先讀核准的 `docs/spec-lookup.html`、AGENTS、README、PROGRESS、部署／既有開發紀錄。`~/.machine-role` 為 air。依使用者指定保留 `air/lookup-view`，沒有讀寫 `.git`、查分支、fetch／pull、切分支、commit、push、部署或任何外部網路／API 請求。使用者既有規格與其他專案不修改。本次只實作及離線驗證，Claude 負責後續驗收與獲授權的正式操作。
- 可驗證成果：單一查詢框，2–100 個字元，NFKC 全半形及英文大小寫正規化；完整藥證／健保碼、藥名前綴、包含文字依序排名，同級依固定索引順序。`q` 為 OE 相容入口，單一藥證直接開啟；`license` 直接開啟並優先於 q。清單 50 張分批、有／無標籤；章節目錄與完整原文、版本與日期、TFDA im_detail_1、ChemoDrugStable 健保給付入口。無原文者只有基本資料與 TFDA 連結。History API 支援清單／仿單切換與上一頁／下一頁；不使用 innerHTML，動態資料一律作文字。
- 資料決策：`catalog.json` schema 2 用 columns＋rows，不重複欄位名；只放清單／查詢所需七欄。只為有原文的藥證產生內容檔，不發布 search_text、HTML、PDF、價格與歷史事件；後兩者既有官方來源與格式驗證仍保留。舊同義詞審查仍供發布稽核，不作查詢擴詞。10,000,000 bytes 查詢索引關卡先硬擋，現有規模不需分片。900,000,000 bytes 網站關卡在 release 與 preflight 各自檢查；包含 release.json 自身，manifest／preflight／主管摘要交叉核對容量。整個候選版成功才切 active，超限測試確認保留舊版。
- 日期決策：共用既有日期窗／newest_document／限速及 64 MiB 上限，另用 backfill-state 游標。終點固定為首次啟動時的臺灣上一個完整日，避免長回補一直追著新日期跑；完成後銜接既有增量補到最新完整日。不猜官方最早可用起始日。續跑起始日留白或沿用，格式／游標錯誤先停；完成前不提早標 no_document，完成後保留既有下載文件，其餘有效藥證設 no_document。排程完成後只做增量；未完成維持原行為，手動 per_license 保留 fallback。日期回補不呼叫院內排序，也不讀院內資料。
- 原子邊界：程序每窗更新本機成功游標／錯誤，GitHub 維持整輪成功、驗證後一次 commit／push；失敗不提交，新 run 從上一個已提交批次重跑，可能重抓該失敗批次的成功窗。超限不能跳過，錯誤含日期窗與原因。授權 variables、兩個手動勾選、schedule 鎖、新鮮度、reviewer、同版自動部署政策都保留。

工具檢查（pass，全部離線）：

```sh
python3 -m unittest discover -s tests -p 'test_*.py'
# 99 tests, OK
node --test tests/*.test.mjs
# 16 passed, 0 failed
node scripts/prepare-e2e.mjs
# 114 張藥證、113 份有結構化原文；索引 16,076 bytes
node node_modules/@playwright/test/cli.js test --list
# 成功列出 13 個 Chromium 測試，不代表執行通過
node --check web/app.js
node --check web/lookup.js
node --check scripts/build-lookup.mjs
node --check scripts/verify-deployed.mjs
node --check tests/e2e/search.spec.mjs
# 語法通過
```

- PyYAML BaseLoader 解析 3 份 workflow；把 GitHub expression 替為 placeholder 後，35 個 run block 全數 `bash -n` 通過。這不是 actionlint 或 GitHub 線上驗證。
- 新測試涵蓋排名／全半形／欄位限定、重複藥證與索引超限保留上一版、900 MB 實際邊界（稀疏暫存檔）、容量稽核不一致拒絕、日期授權、1／200 窗、續跑／固定終點、空窗、失敗游標、超大回應不跳窗、較新版本保留、非有效藥證、院內排序不被呼叫、完成後排程只增量、手動逐張 fallback、日期回補到完整 release／preflight／核准摘要。

離線容量與建置（pass，非正式發布）：

```sh
node scripts/build-lookup.mjs \
  --input output/authorized-real-20260916/release/releases/real-small-batch-20260916-v3/documents.json \
  --output output/lookup-review/site
# 22,494 張既有有效藥證、7 份原文、219 個章節
# 索引 3,829,389 bytes；7 份仿單合計 43,902 bytes，平均 6,271.7 bytes
# 網站總和 3,892,403 bytes；Pagefind 不存在，僅 7 個內容 JSON
python3 tools/pipeline/static_release.py --release-id lookup-c032 \
  --release-root output/lookup-fixture-release \
  --source-dir tests/fixtures/pipeline_sources \
  --structured tests/fixtures/structured-real-sample.json \
  --app-revision aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa \
  --data-revision bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb \
  --allow-small-fixtures --activate
# fixture release ready=true：2 張藥證、1 份有原文、網站 30,435 bytes
# 此為合成／既有 fixture，SHA 是測試用字串，不是實際發布
```

- 以既有 7 份真實仿單平均大小推估：固定索引／程式約 3.85 MB ＋ 22,494 × 6,271.7 bytes，約 **144.9 MB**。僅小樣本估算，未取得長短代表性樣本或全量資料；正式上限仍看實際網站 bytes。單份 real-sample fixture 則 9,210 bytes。
- 自己檢查：以開工前暫存副本比對來源差異（未用 git diff），檢查公開索引／原文檔不含 PDF／院內欄位／重複 search_text，原文只有 textContent，URL 由藥證產生；工作範圍限本 repo。Pagefind 套件從 package／lock 移除，原 build/test 改名，舊全文效能量測腳本移除；未清除既有 node_modules 或舊歷史輸出。
- Chromium（未驗證）：實際執行 `node node_modules/@playwright/test/cli.js test`，webServer 於 `socket.bind` 被沙箱拒絕 `PermissionError: [Errno 1] Operation not permitted`；未啟動瀏覽器，13 項互動／手機／console／正式 smoke 不能宣稱通過。未繞過限制或以替代檢查冒充瀏覽器結果。Claude／使用者視覺及操作驗收尚未做。
- 外部未驗證：官方最早日期、單窗真實大小、TFDA 頻率回覆、GitHub workflow／schedule／data-state 原子提交、reviewer、Pages、線上 smoke 與第 3 階段反向串接。正式 1 窗實測及發布仍交 Claude 另行取得授權後執行。

本輪來源檔清單（不含本機 generated output）：

- 前端：`web/app.js`、`web/index.html`、`web/styles.css`、新增 `web/lookup.js`。
- 建置與 smoke：`package.json`、`package-lock.json`、`scripts/prepare-e2e.mjs`、`scripts/verify-deployed.mjs`；`scripts/build-pagefind.mjs` 改為 `scripts/build-lookup.mjs`；移除 `scripts/measure-search.mjs`。
- Pipeline：`tools/pipeline/static_release.py`、`release_preflight.py`、`approval_summary.py`、`fetch_updates.py`、`sync_structured.py`、`state_manifest.py`。
- Workflow：`.github/workflows/refresh-data.yml`、`ci.yml`；deploy-pages 本身政策未改。
- 測試：`tests/pagefind-build.test.mjs` 改為 `tests/lookup-build.test.mjs`、新增 `tests/lookup.test.mjs`、`tests/test_date_backfill.py`；修改 `tests/deployed-smoke.test.mjs`、`tests/e2e/search.spec.mjs`、`tests/test_static_release.py`、`tests/test_approval_summary.py`、`tests/test_workflow_guards.py`、`tests/test_offline_deployment.py`。`tests/fixtures/pagefind-search-sample.json` 改名 `lookup-sample.json` 並補合成成分欄位。
- 文件：`README.md`、`SPEC.md` 現行範圍註記、`PROGRESS.md`、`CHANGELOG.md`、`docs/deployment.md`、`docs/integration.md`、`docs/static-releases.md`、`docs/data-state-branch.md`、本開發紀錄。核准的 `docs/spec-lookup.html` 保持原樣。


### 2026-12-01：C-033 日期窗失敗保留進度、逾時拆窗與明確跳日

- 接續 C-032 checkpoint；讀取 AGENTS、README、SPEC 現行範圍、PROGRESS、部署與開發紀錄。機器 ~/.machine-role=air；遵守本輪限制，未讀寫 .git、查／切分支、commit、push、呼叫外部網路、TFDA 或 GitHub。使用者提供 run 46457701161：2018-01-11 起 157 個空窗成功，但 2022-04-30..2022-05-09 逾時造成整批未提交；本輪只用 fixture／mock 重現，未連線查 run。
- 可驗證成果：日期回補及增量的後續請求失敗時，已完整成功的窗／子窗及游標仍能通過資料完整性檢查、供 workflow 一次原子保存；整輪 exit 1 且保留清楚錯誤，不能觸發自動發布。
- 實作：先解析與選好整窗所有文件，再開始寫文件、建庫狀態、游標。請求／解析失敗且本輪已有成功窗或明確跳日時，UpdateBatchError 帶進度報告，CLI 寫 structured-sync.json 及 GITHUB_OUTPUT partial_progress=true。任何文件寫入階段失敗不產生標記。workflow 只有標記存在或整體成功才執行驗證，驗證成功才 commit；未使用 continue-on-error，也未吞掉原始非零狀態。
- 保存與發布分開驗證：state_manifest --checkpoint-report 必須核對本輪連續完成窗、最後完成窗、next_date 等於失敗起日，以及狀態 last_error 與報告一致；零成功窗必須有狀態一致的向前跳日證據。九來源／SHA／筆數、文件內容與 downloaded 對應、資料 tree hash 及 95 MiB 單檔門檻全部照常檢查。部分保存 manifest 標 partial_progress=true；此選項不得搭配發布預檢，一般發布仍拒絕 last_error。
- 日期 read timeout=240 秒，逐張=45 秒；日期協調器每個窗共三次，2／4 秒退避、保留 Retry-After（最多 60 秒）及所有請求 2 秒間隔，底層 transport 設 attempts=1 避免重試相乘。持續逾時依 10→5→1 日拆窗；5xx 重試耗盡及格式／超限錯誤直接失敗。每次原／子窗 log 包含 documents、response_bytes、elapsed_seconds、attempt 與錯誤；成功報告記實際子窗。64 MiB 上限不變。workflow 時限調為 120 分鐘，避免 10／5／1 日各三次 240 秒先超過原本 30 分鐘時限；人工取消及強制終止仍不保證保存。
- 新增 backfill_skip_to_date：只能明確手動 date_backfill、尚未完成、嚴格向前且不超過固定終點；留白維持原游標。cursor_skips 與 log／report 留 from_date、to_date、recorded_at。沒有修改實際資料游標，也沒有把 157 空窗輸出冒充本機 API 實測。回補上限新增 400；計算原始十日窗，拆分子窗不另扣上限。

工具檢查（pass，離線）：

```sh
python3 -m unittest discover -s tests -p 'test_*.py'
# 111 tests, OK
node --test tests/*.test.mjs
# 16 passed, 0 failed
```

- 新增／更新測試：逾時或 5xx 後成功、沒有重複保存；持續逾時三次後 5 日再 1 日拆分、間隔與 log 耗時；157 空窗後失敗保留 next_date=2022-04-30、last_completed_window.end=2022-04-29；增量兩個成功子窗後失敗保留游標；CLI exit 1 仍輸出進度標記；無進度及本機寫入失敗無標記；向前跳日、同日／倒退／超過終點／完成後／排程／逐張拒絕；跳日後立即失敗仍保存明確跳日紀錄；400 窗可用；日期 240／逐張 45 秒與 64 MiB 保留。
- 部分進度不繞過驗證：成功子窗報告可建立 checkpoint manifest，但一般發布驗證仍拒絕未解決錯誤；文件損壞、官方 raw 損壞、報告游標遭修改，均拒絕提交。workflow 條件與原有成功排程發布限制有回歸斷言。
- 額外工具檢查：PyYAML BaseLoader 解析 3 份 workflow，將 GitHub expression 替換為 placeholder 後，35 個 run block 全數 bash -n 通過；只檢查語法，未執行其中命令，未使用 Git。
- 自己檢查：比對 /tmp/tfda-c033-before 開工副本與修改檔，保留原有差異，不以 git diff 讀取 .git。變更限本輪 pipeline、refresh workflow、測試及相關文件；未改前端或其他專案。
- 使用者驗收：尚未進行。未驗證：TFDA 真實慢回應／頻率、GitHub Actions 條件與原子 commit／push 的正式執行；沒有外連、部署或 Chromium 驗收。本輪所有修改保持未提交。

修改檔：.github/workflows/refresh-data.yml；tools/inserts/tfda_structured.py；tools/pipeline/fetch_updates.py、sync_structured.py、state_manifest.py；tests/test_date_backfill.py、test_fetch_updates.py、test_inserts_structured.py、test_workflow_guards.py、新增 test_partial_progress.py；README.md、PROGRESS.md、CHANGELOG.md、docs/deployment.md、docs/data-state-branch.md、本紀錄。

### 2026-12-01：C-034 XML 宣告誤擋與精確診斷

- 接續 C-033 checkpoint。使用者提供 run 46462305512：2022-04-30..2022-05-09 收到 88,886 bytes、耗時 115 秒，被整份 payload 的 DOCTYPE／ENTITY 搜尋拒絕；欄位內嵌 HTML 是可能原因，未取得真實回應確認。機器 air；本輪未讀寫 `.git`、切分支、提交、推送或呼叫外部網路。
- 移除全回應字串掃描，改以標準函式庫 Expat 單次解析接 ElementTree TreeBuilder，保留 namespace 與欄位文字。DefaultHandler 只在真正 `<!DOCTYPE` 語法 token 開頭拒絕，取得宣告起始 byte；CDATA 與跳脫文字走 CharacterDataHandler，不誤擋。停用 parameter entity parsing，另設 EntityDeclHandler／ExternalEntityRefHandler 拒絕；DTD 在讀取 subset 前已停止，自訂內部／外部實體均不展開。獨立 ENTITY 宣告屬 XML 語法錯誤，仍拒絕。
- 宣告與 XML 語法錯誤的 APIResponseError 帶零起算 byte offset，以及最多 200 原始 bytes 的 context 範圍／總長度；bytes repr 跳脫控制字元，避免多行或巨大輸出。既有日期窗 logger 會記錄該訊息（維持 500 字元上限）；沒有放寬整窗驗證或改動游標流程。
- 新增回歸測試：prolog DTD、內部 ENTITY、外部 SYSTEM 與獨立 ENTITY 拒絕；UTF-8／UTF-16 LE／BE 精確位置；CDATA／跳脫文字的 HTML 宣告與 namespace 原文保留；billion laughs 在建立 root／傳入文字前拒絕；第二份文件標籤錯配附精確位置、控制字元跳脫與短片段，舊輸出保留。日期窗整合確認先成功一窗後，下一窗含壞文件時只記兩次請求、不重試／拆窗、不保存該窗任何文件，游標停在失敗窗，log 有位置及片段。

工具檢查（pass，全部離線）：

```sh
python3 -m unittest discover -s tests -p 'test_*.py'
# 116 tests, OK
node --test tests/*.test.mjs
# 16 passed, 0 failed
```

- 自己檢查：使用 `/tmp/tfda-c034-before` 開工副本比對本輪檔案，未使用 Git；修改限解析器、兩份測試與 CHANGELOG／PROGRESS／本紀錄。使用者驗收與原日期窗的正式 TFDA／Actions 重跑未驗證；所有變更保留未提交。

### 2026-12-01：C-035 仿單閱讀與 OE 窄版側欄

- Checkpoint：接續 C-034；已讀專案 AGENTS、README、SPEC 現行範圍、PROGRESS 及開發紀錄。`~/.machine-role=air`。依本輪明確限制，不查／修改 `.git`、切分支、commit、push 或連外；只改前端、前端測試與本輪允許的兩份文件。未更新 PROGRESS，未修改 pipeline、workflow 或其他專案。
- 可驗證成果：一般頁及 360–500 px iframe 內容易閱讀；編號分段仍保留完整原文；章節可收合與跳轉，原本兩種 URL 查詢、返回、資料涵蓋與出處不變。
- 設計：使用系統字型，正文 16–17 px／1.8 倍行高／最寬 38em；段落留白，章節 h3、小標 h4、原編號加粗。亮底深字與 prefers-color-scheme 深色變數分離；保留免責、涵蓋、資料日期與來源。窄版縮小卡片間距，藥名最多顯示兩行的高度並可捲動讀取全名；頁首藥名與可換行的常用章節按鈕 sticky，尊重 safe-area。
- 原文：`web/label-text.js` 只算切點、切取原字串；2.1／5.1、(1)／（1）、1.／一、等另起段，短的獨立階層編號行成為小標。不重新組字、不使用 innerHTML；常見小數劑量與章節參照避免誤判。DOM textContent 逐字保留（包含原空白），可見文字忽略版面空白後與來源相同。
- 操作：原生 details／summary 保留收合內文供瀏覽器尋找；用法用量預設展開，其餘收合。六類常用章節只在有對應原章名／路徑時出現，特殊族群也比對腎／肝功能標題；同類多章全部打開並跳第一章。「全部章節」開完整目錄；「全部展開／全部收合」控制原文章節。跳轉更新 hash、聚焦 summary；ResizeObserver 依真實頁首高度設定捲動留白。對外網址保留 target=_blank／rel=noopener noreferrer；內部連結維持同框 history。

工具檢查（pass，離線）：

```sh
node --test tests/*.test.mjs
# 20 passed, 0 failed；含新編號及既有真實／合成樣本逐字保留
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -p 'test_*.py'
# 116 tests, OK
npm run prepare:e2e
# 成功；114 張測試藥證、5,506 個測試章節
npm_config_offline=true npm_config_update_notifier=false npx --no-install playwright test --list
# 18 tests；只確認測試可載入，不代表互動通過
```

- 工具檢查（受阻／未驗證）：實際執行 `npm_config_offline=true npm_config_update_notifier=false npx --no-install playwright test`；既有 webServer 在 `127.0.0.1:4173` 的 socket.bind 得到 `PermissionError: [Errno 1] Operation not permitted`，exit 1，瀏覽器測試尚未開始。未繞過沙箱；不能宣稱 18 項 Chromium、瀏覽器尋找、iframe history、版面寬度、深色對比、console 或畫面截圖已通過。
- 自己檢查：以 `/tmp/tfda-c035-before` 開工副本比對修改，未使用 Git。逐段檢查原文字節與 DOM 安全、同框導覽／hash、外連隔離、明暗 CSS 與窄版 scroll-margin；未做可視化審片，程式閱讀不等於視覺驗收。
- 使用者驗收：尚未進行。未驗證／下一步：在允許本機伺服器的環境重跑 prepare:e2e 與 Playwright；在實際 OE Chrome 360／500 px 側欄確認章節跳轉、瀏覽器尋找及上一頁，檢查亮／暗兩版畫面。所有修改保持未提交。
- 本輪來源修改：`web/app.js`、`web/styles.css`、`web/index.html`、新增 `web/label-text.js`；新增 `tests/label-text.test.mjs`、更新 `tests/e2e/search.spec.mjs`；`CHANGELOG.md`、本紀錄。prepare:e2e 另重建本機 generated `output/e2e`，不作為來源交付。


### 2026-12-01：C-036 新版閱讀 smoke 與 TFDA 逐日更新

- Checkpoint：接續 C-035 閱讀版與 C-034 XML 修正，讀取 AGENTS、README、SPEC、PROGRESS、相關部署與開發紀錄；`~/.machine-role=air`。依本輪明確要求未讀寫 `.git`、查／切分支、commit、push、部署或呼叫外部網路。使用 `/tmp/tfda-c036-before` 開工副本比對，沒有操作 Git；`web/*` 與 `tests/label-text.test.mjs` 本輪逐字未改，保留先前未提交設計。
- 可驗證成果：新版目錄操作可供 E2E 與正式 smoke 共用；回補及增量逐日續跑，HTML／錯誤轉址重試耗盡後只保存先前成功日，失敗日不保存、不前移。
- UI 判定：真實目錄仍是 details 內的 nav／ol／a，href 指到 section-N，點擊會展開 details、更新 hash 及聚焦 summary。問題是 getByRole 預設忽略收合 details 內的 nav。保留設計與可及性語意，修正測試先點常用章節的「全部章節」。正式 `verify-deployed.mjs` 在 q、license 入口各自打開目錄、核對 href、點章節並等 open summary，最後核對至少有一份非空原文。第一章可能只有標題，因此不以第一章原文區塊有沒有高度作成功條件。使用者描述的搜尋表單狀態可能來自外層測試 page；verifyDeployment 另開瀏覽器，不能僅據此認定 q 沒執行。此為程式閱讀結論，本輪未取得實際瀏覽器 trace。
- 日期設計：Query 在發出請求前拒絕多日範圍；windows 固定逐日，backfill／incremental 共用，保留 schema、欄位名與既有 next_date，不需手動搬移游標。回補允許 1／30／100／300／600 天，增量允許 1–3 天，排程最多追補 3 天。refresh 時限 330 分鐘，600 ×（2＋15）秒約 170 分鐘，另留驗證保存餘裕；未保證大量 240 秒逾時重試仍在時限內完成。
- 伺服器錯誤：新增 TFDAServerError；只檢查回應前綴（支援空白、BOM、大小寫、UTF-16），遇 <!DOCTYPE html 或 <html 即失敗；XML 欄位內 HTML 仍照 C-034 保留。官方轉址 handler 在跟隨 aspxerrorpath 前拒絕，最終 URL 也再檢查；非官方轉址仍拒絕。協調器最多三次，退避 2／4 秒並維持 limiter，transport attempts=1 避免重試相乘。64 MiB 長度／實讀保護與原 XML 安全檢查不變。一天完成即釋放解析文件及準備寫入資料，只保留統計與游標，避免跨天累積。
- 完整性：移除 10→5→1 拆窗；checkpoint report 的失敗窗與成功窗必須起訖同日且連續，仍核對最後完成窗／游標／last_error 與九來源、文件、雜湊及容量。已有多日歷史 checkpoint 的 next_date 照原值接續，這個新限制僅用於本輪部分進度證據。lag 原本就按 next_date 至上一個臺灣完整日的未完成日數計算，保留公式與 14 天門檻，新增固定日期測試，主管摘要明示每日處理方式。
- 實測依據：僅使用使用者提供的 GetDrugDoc 量測，沒有重查 API：三個單日樣本 6–23 份、8.6–23 MB、5.6–13.6 秒；2022-04-30..2022-05-09 多日窗約兩分鐘後回 HTTP 200 HTML 或 302 aspxerrorpath。部署手冊已標示量測來源，未當成本機驗證。

工具檢查（pass，離線）：

```sh
python3 -m unittest discover -s tests -p 'test_*.py'
# 120 tests, OK
node --test tests/*.test.mjs
# 20 passed, 0 failed
npm run prepare:e2e
# 114 張測試藥證、5,506 章，索引 16,076 bytes
npm_config_offline=true npm_config_update_notifier=false npx --no-install playwright test --list
# 18 tests，可載入不代表執行通過
node --check scripts/verify-deployed.mjs
node --check tests/e2e/search.spec.mjs
# JS 語法通過
```

- 測試證據：1 天窗續跑／固定終點／完成切增量；所有回補選項及舊選項拒絕；3 天增量上限與剩餘日數；157 個空日成功後 HTML 連續三次錯誤，next_date=2022-04-30、最後完成日=2022-04-29，退避恰為 2／4 秒；HTML 後成功只寫一次；HTML／aspxerrorpath transport 重試與跟隨前拒絕；64 MiB 超限拒絕；損壞 XML 不重試；偽造多日 checkpoint 拒絕；文件／來源損壞仍不能保存。既有原文／DOCTYPE／實體安全測試全保留。
- 另以 PyYAML BaseLoader 解析 3 份 workflow；替換 GitHub expression 為 placeholder 後 35 個 run block 全數 `bash -n` 通過。這是離線語法檢查，未執行 shell block 或 GitHub workflow。
- 工具檢查（受阻／未驗證）：執行 `npm_config_offline=true npm_config_update_notifier=false npx --no-install playwright test`，webServer 於 `127.0.0.1:4173` socket.bind 回 PermissionError: [Errno 1] Operation not permitted，exit 1。18 項瀏覽器測試尚未開始；不能宣稱 q／license 正式 smoke、目錄互動、手機、console 或視覺通過。未繞過沙箱。
- 自己檢查：與開工副本比對變更、逐段檢查收合目錄查找及逐日保存順序；前端原有差異完整保留。使用者驗收尚未進行；正式 TFDA／Actions／Pages 未驗證。下一步由 Claude 在可啟動 server 的環境重跑 prepare:e2e 與 Playwright，再另行授權正式小批／發布。

本輪來源修改（全部未提交）：

- smoke／E2E：`scripts/verify-deployed.mjs`、`tests/e2e/search.spec.mjs`。
- pipeline：`tools/inserts/tfda_structured.py`、`tools/pipeline/fetch_updates.py`、`sync_structured.py`、`state_manifest.py`、`approval_summary.py`、`.github/workflows/refresh-data.yml`。
- Python 測試：`tests/test_date_backfill.py`、`test_fetch_updates.py`、`test_inserts_structured.py`、`test_partial_progress.py`、`test_state_manifest.py`、`test_approval_summary.py`、`test_workflow_guards.py`、`test_offline_deployment.py`。
- 文件：`README.md`、`PROGRESS.md`、`CHANGELOG.md`、`docs/deployment.md`、`docs/data-state-branch.md`、`docs/supervisor-guide.md`、本紀錄。prepare:e2e 另重建本機 generated `output/e2e`，不作來源交付。

### 2026-12-01：C-037 參照編號誤切與首屏壓縮

- Checkpoint：接續 C-036；已讀 AGENTS、README、SPEC 現行範圍、PROGRESS 與 C-035／036 紀錄。機器 air。依本輪限制未讀寫 `.git`、查／切分支、commit、push、連外或部署；既有未提交修改保留。修改前複製允許的來源檔至 `/tmp/tfda-c037-before`，並建立來源 SHA-256 清單（排除 `.git`、dependencies、generated output 與 caches），供本輪差異及範圍檢查。不修改 PROGRESS。
- 可驗證成果：Herceptin 原句中的 `[見副作用/不良反應(8)]` 不另起編號段；`建議起始劑量為4毫克/公斤`、`4.5 mg`、`2.1倍` 不誤切，合法編號仍分段。560px 以下的仿單標題完整位於首屏前 300px，免責全文仍在 DOM 並可展開；桌機保留完整顯示。後者已寫入 E2E，但受環境限制尚無瀏覽器通過證據。
- 分段：只在文字開頭（可含前導空白）、換行或 `。；;：:！？!?` 後接可選空白時辨認編號；緊接 `] ） ) 】 、 ， ,` 及句末標點時不辨認為編號。既有小數／劑量 guard 保留，章節參照的「節／項／章」排除限定為非後接漢字，避免把「項目內容」誤判為參照。仍以 offset 切原字串，無重寫、刪字或 innerHTML。
- 窄版：標題 1.4rem，隱藏眉標及長副標；免責用原生 details／summary，全文始終保留。涵蓋資料用短的一行顯示結構化份數／總數與完整日期，完整版僅視覺隱藏、仍供輔助技術讀取。仿單頁用原生 details「重新查詢」收合表單；清單／首頁保持展開，切回桌機自動展開表單與免責。媒體條件為 max-width:560px，保留既有閱讀卡片與正文規則，原日期警告仍顯示。
- 測試：新增兩項 Node 測試，涵蓋使用者原句、章節參照、inline 編號、開／閉括號、句末標點、空白、CRLF、帶空白或直接接漢字的正向小標；所有輸出仍逐字等於來源。E2E 加入真實參照段落，核對 DOM 逐字與可見文字去除排版空白後一致；新增 320／360／500／560px 的標題底部 <=300px、chips 可見、單行涵蓋、無橫捲、免責 DOM／Enter／Space、重新查詢及 history／桌機展開檢查。既有手機查詢 helper 先展開搜尋面板。

工具檢查（pass，離線）：

```sh
node --test tests/*.test.mjs
# 22 tests, 22 passed, 0 failed
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -p 'test_*.py'
# Ran 120 tests, OK（只加禁止寫 pycache 的環境變數）
node --check web/app.js
node --check web/label-text.js
node --check tests/e2e/search.spec.mjs
# 語法檢查通過
node node_modules/@playwright/test/cli.js test --list --workers=1
# 19 tests；只確認載入，不代表互動或視覺通過
node /tmp/tfda-c037-e2e/prepare.mjs
# 114 張測試藥證、5,506 章，索引 16,076 bytes
```

- E2E 準備：複製既有 `scripts/prepare-e2e.mjs` 至 `/tmp`，只換專案根路徑及輸出根路徑；原腳本未改動。臨時 Playwright config 匯入專案原設定，只將 testDir／server cwd 設成專案絕對路徑、server 靜態資料及 outputDir 改放 `/tmp/tfda-c037-e2e`。無下載套件或瀏覽器，未重建專案 output。
- 工具檢查（受阻／未驗證）：`node node_modules/@playwright/test/cli.js test --config=/tmp/tfda-c037-e2e/playwright.config.mjs --workers=1` exit 1；原 webServer 在 `127.0.0.1:4173` 的 `socket.bind` 回 `PermissionError: [Errno 1] Operation not permitted`。19 項尚未進入瀏覽器，未繞過沙箱；不能宣稱標題實際位置、免責鍵盤操作、桌機版面、console、iframe 或明暗畫面已驗證。
- 自己檢查：與開工副本逐段比對，確認只追加本輪修正；來源 hash 清單確認只改允許的 8 檔。保留收合內容與標準 summary 鍵盤行為、外連及原文切取方式。程式閱讀不等於視覺通過；使用者驗收尚未進行。
- 未完成：在允許本機 server 的環境重跑 19 項 Playwright（`--workers=1`），確認前 300px 與桌機／窄版實際畫面，再進行使用者驗收。
- 本輪修改（全部未提交）：`web/label-text.js`、`web/app.js`、`web/index.html`、`web/styles.css`、`tests/label-text.test.mjs`、`tests/e2e/search.spec.mjs`、`CHANGELOG.md`、本紀錄。

### 2026-12-01：C-038 四項 E2E 失敗的 trace 診斷與同步修正

- Checkpoint：接續 C-037，讀取 AGENTS、README、PROGRESS、相關開發紀錄及 Claude 留在 `test-results` 的四份 error-context／trace.zip。機器 air；使用 playwright skill，依使用者要求修既有 `@playwright/test` 案例。未讀寫 `.git`、查／切分支、commit、push、連外或部署；未更新 PROGRESS。開工副本及來源 SHA-256 清單在 `/tmp/tfda-c038-before`，保留所有既有未提交修改。
- 可驗證成果：原版號／日期內容、完整外連、無原文不抓內容檔、50→100→110 且藥證不重複等斷言保留；等待頁面完成載入再檢查，桌機／窄版的表單及清單行為都有檢查。

逐項判定（依既有 trace 的工具證據及程式閱讀，不冒充本輪瀏覽器重現）：

1. **license 深連結：測試等待預算不足。** `.label-version` 為 element not found，非文字不同或被 CSS 隱藏。catalog 回應約 4.03 秒，接著原文約 6.08 秒；原 5 秒 assertion 在原文完成前結束。版本／日期的組字與 fixture 均正確，原文字斷言不變，採 15 秒有界重試。
2. **外連：測試計數競態。** trace 的 count 在原文 request 完成前取得 5（頁尾四個＋先建立的食藥署入口）；失敗截圖已顯示第六個健保連結。CSS locator 原本也包含收合內容，並非 details／隱藏頁首刪除連結。改等「已開啟仿單」再用重試式 `toHaveCount(6)`，另核對 footer 四個及 resource-links 兩個；逐一核對 `target=_blank`、`rel=noopener noreferrer`。
3. **無結構化仿單：環境準備超時，未見 UI 功能失敗。** 建立 page 約 19.19 秒，beforeEach 共約 26.74 秒；30 秒到期啟動 After Hooks，trace 顯示後續基本資料、唯一外連、零章節及未請求內容檔的斷言都完成，最終畫面也正確。單例上限改 90 秒（含 fixtures／beforeEach），不改產品流程；在 1280／360px 各核對完整成功狀態及桌機搜尋框可見、窄版收合。
4. **分批清單：環境準備超時，尚未進入 batching。** browser launch 約 20.35 秒、create page 約 15.58 秒，beforeEach 共約 51 秒；After Hooks 在 search 操作開始時就啟動。原文 `Received string: ""` 同時帶 `Runtime.callFunctionOn ... session closed`，為 teardown 關閉 context，不能判為空的結果或隱藏表單。改等首頁程式就緒，search 等 q URL 與明確完成／無結果／非法輸入狀態，避免否定 loading 斷言把舊訊息誤作成功；在 1280／360px 保留 50→100→110、更多按鈕隱藏與 110 個唯一藥證，新增最後筆數訊息檢查。

- 範圍決定：本輪只改 `tests/e2e/search.spec.mjs` 與兩份紀錄；`web/*` 包含 C-037 的窄版與原文編號修正保持逐字不變。版面條件仍僅在 <=560px 收合；desktop 的 notice／search-panel 仍自動展開。沒有依未知原因變動產品流程，也沒有刪除或放寬結果內容斷言。

工具檢查（pass，離線）：

```sh
node --test tests/*.test.mjs
# 22 passed, 0 failed
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -p 'test_*.py'
# Ran 120 tests in 42.928s, OK；只加禁止寫 pycache 的環境變數
node --check tests/e2e/search.spec.mjs
# 語法通過
node /tmp/tfda-c038-e2e/prepare.mjs
# 114 張測試藥證、5,506 章，索引 16,076 bytes
npm_config_offline=true npm_config_update_notifier=false npm_config_cache=/tmp/tfda-c038-e2e/npm-cache npx --no-install playwright test --workers=1 --list --config=/tmp/tfda-c038-e2e/playwright.config.mjs
# 19 tests，exit 0；只確認載入，不代表瀏覽器執行通過
```

- E2E 準備僅複製既有 prepare 腳本至 `/tmp`，替換專案根路徑與輸出路徑；暫存 config 匯入原設定，testDir／server cwd 使用專案絕對路徑，site／outputDir 放 `/tmp/tfda-c038-e2e`。未修改 scripts、原 config、專案 output 或 Claude 留下的失敗證據；強制不重用既有 server，避免測到舊前端。npx 使用已安裝套件、offline／no-install，npm cache 也置於 `/tmp`。
- 工具檢查（受阻／未驗證）：`npm_config_offline=true npm_config_update_notifier=false npm_config_cache=/tmp/tfda-c038-e2e/npm-cache npx --no-install playwright test --workers=1 --config=/tmp/tfda-c038-e2e/playwright.config.mjs` exit 1；webServer 的 `127.0.0.1:4173` socket.bind 得到 `PermissionError: [Errno 1] Operation not permitted`。未繞過沙箱；本輪尚未進入瀏覽器，不能宣稱四個修正案例、iframe history、桌機／窄版、console 或視覺通過。
- 自己檢查：以開工副本比對 E2E 改動及來源 hash 清單，不使用 Git；確認只有 `tests/e2e/search.spec.mjs`、`CHANGELOG.md`、`docs/develog.md` 三份來源有變更，所有 `web/*` 逐字相同。無產品 DOM／CSS／原文修改。使用者驗收尚未進行。
- 未完成／接續：由可開本機 server 的環境，先 `npm run prepare:e2e` 再 `npx playwright test --workers=1`，驗證這次的同步修正與桌機／360px 實際操作；所有變更保持未提交。

### 2026-12-01：C-039 無法取得的回補日期與逐張補齊

- Checkpoint：接續 C-036 的逐日更新流程與目前 C-038 紀錄；使用者提供 Actions run 46474093593：2022-04-30..05-05 各為零份，05-06 三次約 115 秒後遇 aspxerrorpath。此為使用者提供的證據，本輪未連外重查。機器 air；第一個操作為唯讀 `git status --short --branch`，發現既有多份修改，依本輪要求不切分支、不修改 .git、不 commit／push。目標 origin/main（6e51421）與工作樹指定程式相同採用使用者已提供的前提，不額外讀 Git 物件。
- 可驗證成果：回補遇單日伺服器錯誤可繼續且保留覆蓋缺口；未知藥證會逐張補，不會因漏查日期誤標無文件。只修改使用者允許的程式、workflow、Python 測試及三份文件；PROGRESS 不在允許範圍，未更新。
- 取捨：只有 HTML／aspxerrorpath、timeout（包含 URLError 包裝）及 HTTP 5xx 可記為 `unretrievable_days`；記錄 date、error、attempts、last_tried_at。一般回補每日至多 3 次，連敗數跨批保留，成功或明確跳日歸零，連續 5 日即 exit 1；第五日亦已記錄且游標前進。非伺服器錯誤沿用停止規則，解析、完整性與 64 MiB 上限不放寬；增量仍不略過失敗日。
- 續傳證據：checkpoint 驗證把成功日與本輪已記錄失敗日合併核對連續性、最後成功窗及 next_date。五日連敗即使零成功窗、甚至第五日正好是固定終點，仍可安全保存，但未完成／last_error 狀態不能發布；下一輪從保存游標接續。寫入失敗仍無 partial_progress 授權。
- 完成回補後，有未取回日期時未見有效藥證設 pending_per_license，已下載保留 downloaded；沒有失敗日沿用 no_document。逐張排序先跑院內排序，再穩定分組讓 pending_per_license 優先，因此同組院內順序保留。排程先查最多 3 天增量，再補最多 500 張；沒有待補者不做逐張請求。兩階段共用 RateLimiter；另修逐張傳輸內部重試原有最短 1 秒為至少 2 秒，Retry-After 上限及全部授權鎖保留。
- retry_failed_days 僅手動、仍須日期授權；每個既有失敗日只請求一次，成功套用 newest_document 並刪除紀錄，伺服器失敗更新當次 attempts=1 與時間。保留前進／增量游標、固定終點與完成狀態；既有 pending 不直接轉 no_document。重查恢復 circuit-breaker 對應日期時清除該 last_error，依仍在尾端連續的失敗日重算連敗數。
- 涵蓋揭露：state manifest、release coverage、公開 data/coverage.json 及核准摘要新增 unretrievable_day_count 與 pending_per_license_licenses；建置工具在既有涵蓋摘要旁產生固定文字 banner，不修改 web 或 scripts 來源。pending 不計已查證，不增加結構化文字涵蓋率；核准摘要核對兩種缺口數，九來源、downloaded 文件、容量與增量 14 天門檻仍生效。

工具檢查（pass，離線）：

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -p 'test_*.py'
# 129 tests, OK；環境變數只阻止寫 pycache
node --test tests/*.test.mjs
# 22 passed, 0 failed
```

- 測試證據：單日失敗三次後繼續、五日連敗及跨批限制、零成功／最後一天失敗 checkpoint、有缺口轉 pending 與下載者保留、pending 優先及同組院內排序、排程先三天再逐張且共用限速、重查每一天僅一次及移除／保留紀錄、無失敗日舊行為、解析及寫入失敗不放寬。發布整合實際建立 fixture release，驗證公開 banner／coverage、publication preflight 與核准摘要，並確認缺口數不一致仍拒絕。
- 自己檢查：使用 `/tmp/tfda-failed-days-baseline` 開工副本檢視本輪差異，未使用 Git diff；保留原有修改。初輪舊測試對第一個失敗日即停止及排程一天的斷言已依新需求更新，後續全套通過。
- 未驗證／接續：依本輪無網路要求，沒有執行正式 TFDA、GitHub Actions、發布或瀏覽器畫面／互動驗收；需要在獲授權環境審查未提交差異後重跑原回補案例，再核對 data-state 與每日補齊。使用者驗收尚未進行。
- 補充工具檢查（pass）：refresh-data.yml 以本機 PyYAML 解析成功；14 段 run 經替換 GitHub 表達式占位後執行 bash -n，全部 exit 0。最後全套重跑 Python 129／129（4.931s）、Node 22／22（2.939s）。
- 本輪檔案清單：tools/pipeline/{fetch_updates,fetch_structured,sync_structured,state_manifest,static_release,approval_summary}.py；tools/inserts/tfda_structured.py；tests/{test_date_backfill,test_fetch_structured,test_inserts_structured,test_offline_deployment,test_partial_progress,test_workflow_guards}.py；.github/workflows/refresh-data.yml；docs/deployment.md；docs/develog.md；CHANGELOG.md。共 17 份，全部在允許範圍內。
