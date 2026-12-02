# 健保規定程式移植紀錄（C-042）

來源：[LCCtaiwan/chemodrugstable-query，commit 3d4f4e3](https://github.com/LCCtaiwan/chemodrugstable-query/tree/3d4f4e3)。兩個專案同一位作者；作者於本次工作明確授權移入已準備的程式。此為這次的使用範圍記錄，不另宣稱第三方開源授權。未修改來源 repository，也未連線讀取它。

沿用 `tools/nhi/build_nhi_lookup.py` 的 Word 純文字擷取概念，以及 `update_from_official.py` 的下載完整性、PDF 檢查、日期版本檢查。檔案內保留來源署名。

移入後刪除另一套健保品項／TFDA 清單下載、藥證連接、查詢頁及 HTML 模板。改用本專案既有藥證／健保碼映射；直接使用 `rules_source.json` 的固定官方 Word／PDF 網址，不抓取有 bot challenge 的規定頁；官方換檔案網址時由維護者更新 `rulesDocx`／`rulesPdf`。Word 作文字主來源，PDF 作交叉核對。版本比對改讀本專案上次已驗證 JSON，不讀舊網站 `data_version.json`。

C-045 依原專案行為修正：只以品項檔列出的章號為預期，Word 章號後須立即接句點，避免劑量／年齡誤配；重複章號採第一次，避免附錄舊版本覆蓋現行條文。子章找不到時逐層回退父章，`matchedChapter` 記錄實際原文章號，畫面明示；仍找不到就停止，不跳過或補空文字。子章節保留在父章的原文中。純文字保留字詞、標點與行內空白，Word 的段落、換行和 tab 轉為純文字；圖片及版面樣式不在靜態 JSON 中。條文不作全文搜尋。

`tests/nhi_port/` 原有整頁 HTML、舊藥證連接與跨站連結測試不適用，已刪除；必要的章節、版本、Word 擷取、下載保留與失敗停止條件重寫至 `tests/test_nhi_rules.py`，以本地合成 fixture 驗證。刪除不使用的 `template.html` 與僅供參考的 `SOURCE-update-nhi-lookup.yml`。

官方條文提供機關：衛生福利部中央健康保險署；網頁保留官方來源與政府資料開放授權署名。本輪無官方下載；已以協調者提供的本機官方檔案驗證。545 個預期章號找到 544 個，`7.1` 的 tab 分隔格式仍待協調者決定，不產生未通過的規定版本。


## C-046 原頁版型重用

使用者明確要求依 `output/classic-ref/template.html` 與兩張 Herceptin 截圖恢復舊頁。材料由同作者提供、屬本輪授權範圍；來源仍為 LCCtaiwan/chemodrugstable-query 的原健保頁，未讀寫或修改該 repo。直接重用模板的色票、深色頁首、提醒、搜尋列、pill、章節卡、條文框與藥證卡 CSS；只補現有仿單閱讀器、可及性、錯誤提示及手機防橫捲規則。沒有搬入大 HTML 資料包、日期篩選或原 innerHTML renderer。

條文的 chapter-title／section／subsection／detail 分類參考原 `ruleLineKind`；新版 `web/rule-text.js` 以來源 offset 切片，不採用原模板 trim／joinWrappedLine，確保原文、空白與換行不變。原文不插入 innerHTML。完整資料仍從現有 catalog → NHI index／rules 與按需 document JSON 取得，沒有新增 API。C-047 起核准適應症直接取官方驗證快照 `licenses.raw` 的 `適應症` 欄；藥證劑型仍未發布，也沒有健保日期篩選，卡片及統計不補造這些值。

已移除事前審查 UI 模組、對應測試與專用 fixture，以及 README 的操作說明；歷史 CHANGELOG／develog 保留決策記錄。正式條文中的原句仍保留，不因移除 UI 而刪改。
