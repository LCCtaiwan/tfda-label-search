# 健保規定程式移植紀錄（C-042）

來源：[LCCtaiwan/chemodrugstable-query，commit 3d4f4e3](https://github.com/LCCtaiwan/chemodrugstable-query/tree/3d4f4e3)。兩個專案同一位作者；作者於本次工作明確授權移入已準備的程式。此為這次的使用範圍記錄，不另宣稱第三方開源授權。未修改來源 repository，也未連線讀取它。

沿用 `tools/nhi/build_nhi_lookup.py` 的 Word 純文字擷取概念，以及 `update_from_official.py` 的下載完整性、PDF 檢查、日期版本檢查。檔案內保留來源署名。

移入後刪除另一套健保品項／TFDA 清單下載、藥證連接、查詢頁及 HTML 模板。改用本專案既有藥證／健保碼映射；每日由官方頁找整份 Word、PDF，Word 作文字主來源，PDF 作交叉核對。版本比對改讀本專案上次已驗證 JSON，不讀舊網站 `data_version.json`。

章節只作精確比對，避免 `1.1` 誤配 `1.10`；不猜父章節。子章節保留在父章的原文中；數字重複或缺章時停止，由維護者核對，不能自動挑一段。純文字保留字詞、標點與行內空白，Word 的段落、換行和 tab 轉為純文字；圖片及版面樣式不在靜態 JSON 中。條文不作全文搜尋。

`tests/nhi_port/` 原有整頁 HTML、舊藥證連接與跨站連結測試不適用，已刪除；必要的章節、版本、Word 擷取、下載保留與失敗停止條件重寫至 `tests/test_nhi_rules.py`，以本地合成 fixture 驗證。刪除不使用的 `template.html` 與僅供參考的 `SOURCE-update-nhi-lookup.yml`。

官方條文提供機關：衛生福利部中央健康保險署；網頁保留官方來源與政府資料開放授權署名。正式 Word／PDF 日期、現行版型與所有章節仍需首次授權更新確認；本次無官方下載。
