# SDD：OE 側邊欄嵌入精簡模式＋院內品項標記

- 日期：2026-12-05
- 狀態：設計已定，尚未實作
- 版面：`docs/design/side-panel-a/`（方案 A，已核可）
- 資料來源：選 1，由 GAS 讀私人對照表

## 目標

使用者在擴充功能側欄反白藥名後，只會打開一個嵌入頁（不再分仿單、健保兩個 iframe）。院內品項排在最前面，並加上「院內品項」標記。

## 硬性限制

- 原始院內 Sheet 只讀，不新增分頁，也不寫入。
- 以下兩個公開 repo 都不得出現院內藥名、批價碼、許可證清單或院內查詢網址：
  - tfda-label-search
  - oe-extension
- 院內許可證清單只能在執行時取得：先由 GAS（要存取碼）回給擴充功能，擴充功能再用 postMessage 傳給嵌入頁。
- 一般網站版面不受影響：沒帶 `embed=1` 時行為完全不變。

## 元件

### 1. 網站精簡模式（tfda-label-search `web/`）

- `?embed=1` 時，在 body 加上 `class="embed"`：
  - 隱藏 header、說明段、統計 pill 和 footer。
  - 免責聲明收進 `<details>`。
- 仿單分頁改成清單→詳情：
  - 寬度 <900px 時一次只顯示一頁，詳情頁有「‹ 回清單」。
  - 寬度 ≥900px 時左邊是清單，右邊是詳情。
- 仿單清單分成兩組：
  - 「院內品項（n）」：`license_no` 在收到的院內集合中。
  - 「其他藥證（n）」。
- 詳情直接用現有的 `appendLabel`，加上一列可橫向捲動的章節膠囊。沒有 `document_path` 時，只顯示官方仿單入口。
- 接收院內清單：
  - 監聽 `message`，只接受 `event.source === window.parent`，而且 `data.type === "tfda-inhouse-licenses"`、`data.licenses` 是字串陣列。
  - 收到後存在記憶體裡（不存 storage），然後重新分組。
  - 載入完成時，主動送出 `{type:"tfda-embed-ready"}` 給 parent。
- 沒收到清單時：不顯示院內組，清單照原順序排。不能顯示「院內 0」造成誤解。
- CSP：`connect-src 'self'` 不變，postMessage 不受 CSP 限制。

### 2. GAS 新 API（oe-extension `gas/Code.gs`）

- `handleApi_` 新增 `action=inhouseLicenses`，沿用 ACCESS_TOKEN 檢查。
- 用 `UrlFetchApp` 抓私人 repo 的 `mapping.csv`：
  - 走 GitHub contents API 的 raw 格式。
  - token 從 Script Property `FORMULARY_MAP_TOKEN` 讀取（fine-grained、唯讀、只開 tfda-formulary-map）。
  - repo 路徑從 Script Property `FORMULARY_MAP_REPO` 讀取，不寫死在程式裡。
- 只回傳 `對應=藥證` 那幾列的「許可證字號」去重清單，不回傳批價碼或藥名。CacheService 快取 6 小時。
- 失敗時回 `{ok:false, error:"院內清單讀取失敗"}`，不洩漏 token 或網址。
- token 與 repo 路徑只記在 `.gas-deploy/DEPLOY.md`（gitignored）。

### 3. 擴充功能（oe-extension `src/`）

- 側欄 `query-tabs` 改成單一 iframe：`oeLabelQueryUrl?embed=1&q=...`，移除健保分頁 iframe，健保改用網站內建的分頁。
- 背景頁或側欄向 GAS 取得院內清單，存在 `chrome.storage.session`。
- iframe 送出 `tfda-embed-ready` 後，側欄用 `postMessage(..., 嵌入頁 origin)` 把清單傳過去。
- 沒設 GAS 或取不到時，照樣嵌入，只是沒有院內組；設定頁會顯示「院內清單未載入：原因」。

## 測試

- 網站（Playwright，用合成 catalog 與合成院內清單）：
  - embed 時 400px 不會橫向捲動，清單→詳情→返回都正常。
  - 1280px 時是左右兩欄。
  - 沒收到清單時沒有院內組。
  - 非 parent 來源的 message 會被忽略。
  - 非 embed 時畫面和原本一樣（現有測試要全過）。
- GAS（node 單元測試）：
  - CSV 解析只回傳藥證列的字號。
  - token 缺少時回錯誤訊息。
  - 回應中不含批價碼。
- 擴充功能（node 測試）：只建立一個 iframe，網址帶 `embed=1`，postMessage 指定的 targetOrigin 正確。
- 手動：截 390 與 1280 兩張圖，和樣稿 A 對照。

## 分支

- tfda-label-search：`air/compact-mode`。
- oe-extension：新開 `air/side-panel-embed`，從 `air/notebook-buttons` 分出（因為依賴尚未合併的 GAS 工作）。
- 合併到 main 與發布 release 前，都要先問使用者。
