# Codex 任務書：新批價碼先查院內公開藥品查詢頁

工作目錄：本 worktree，分支 `air/hospital-lookup`，從 origin/main 開出。先讀 `docs/superpowers/specs/2026-12-04-formulary-coverage-design.md` 與 `tools/pipeline/formulary_map.py`。

## 背景

`update_mapping` 遇到新批價碼時，目前用「健保價＋藥名」猜許可證，可能猜錯。院內有公開藥品查詢頁，可直接查到每個批價碼登載的許可字號。2026-12-05 已用它人工核對全部 1,516 列：

- 1,266 列一致。
- 58 列原本的比對是錯的。
- 約 130 列院內登載本身有誤，例如登載成另一種藥，或登載的證已註銷。

所以查詢頁要優先用，但不能盲信。

## 硬性限制

- 公開 repo：查詢頁網址不得寫進程式或 workflow 明文，一律從環境變數 `FORMULARY_LOOKUP_URL`（Secret）讀取。程式、測試、log、`$GITHUB_STEP_SUMMARY` 都不得含真實院內藥名、批價碼或網址。測試只用合成 HTML。
- 不新增第三方依賴，只用標準函式庫。
- 既有 mapping 列一律不改，只影響新批價碼。
- 不 commit、不 push（sandbox 無法寫 .git，由 Claude 負責）。

## 查詢頁協定

查詢頁是 ASP.NET WebForms，已實測可用：

1. 用 cookie jar GET `FORMULARY_LOOKUP_URL`。標頭帶瀏覽器 User-Agent 與 `Accept-Language: zh-TW,zh;q=0.9`；少了 `Accept-Language` 會回到空白查詢頁。
2. 從頁面取出所有 `type="hidden"` input，包括 `__VIEWSTATE`、`__EVENTVALIDATION` 等。
3. POST 到同一網址（不是 form action），欄位如下：
   - 上一步取得的所有 hidden 欄位
   - `tbxWord1=`（空字串，代表一次回傳全部品項）
   - `btnWordQry=`頁面上該按鈕的 value
   - `chlQry1_2$0=0`、`chlQry1_2$1=1`（使用中＋停用）
   - `ddlCulture=zh-tw`
4. 回應是一個大表格。資料列至少有 10 欄：
   - 第 0 欄批價碼、第 1 欄藥品名稱、第 3 欄製造商、第 4 欄許可字號、最後一欄藥檔狀態（使用中／停用）。
   - 表頭第 0 欄文字為「批價碼」，要略過。
   - 實測約 4,600 列、回應數 MB，timeout 設 300 秒。
5. 許可字號欄可能是正常字號、`專案進口`、`無/專案進口`、空白，或不存在的字號（例如 `衛署藥製字第000000號`）。去除空白後交給 `license_code` 判斷。

## 要做的事

1. 新增 `tools/pipeline/hospital_lookup.py`：
   - `parse_results(html: str) -> dict[str, dict]`：回傳 `{批價碼: {"license": 原字號去空白, "status": 狀態}}`。同一批價碼有多列時，優先取「使用中」那列。
   - `fetch(url: str) -> dict`：照上面協定取資料並解析。限 HTTPS，回應大小上限 32 MB。
2. `formulary_map.update_mapping` 增加可選參數 `lookup=None`，型別為 callable，無參數，回傳上述 dict。只有在有新批價碼時才呼叫，而且只呼叫一次。呼叫失敗時：
   - 記錄 `report["lookup"]="failed"`，全部退回原本的自動比對，不得拋錯。
   - 成功時記錄 `report["lookup"]="ok"` 與 `report["lookup_used"]=件數`。
3. 新批價碼的判定順序（`NOT_APPLICABLE` 規則仍最先套用）：
   1. 查詢頁的字號在 `active` 中有效，且**通過品名檢查** → `藥證`、`判定依據=院內查詢`。
      - 品名檢查：院內藥名的英文字詞，或括號內商品名字詞（沿用 `_tokens`，排除 GENERIC），與該許可證英文品名或主成分字詞有交集，就算通過。
      - 院內藥名完全沒有英文字詞時，改用中文品名是否有共同的兩個字以上的子字串判斷。
      - 品名檢查是為了擋掉「登載成另一種藥」這類錯誤。
   2. 其他情況 → 走原本三步自動比對。若查詢頁有登載內容，在 `候選` 欄前面加註：
      - 字號無效或註銷：`院內登載 <字號>`
      - 有效但品名不符：`院內登載 <字號>，與品名不符`
      - 專案進口：`院內登載 專案進口`
      - 若自動比對結果是 `待確認` 且查詢頁登載專案進口，改標 `無藥證`、`判定依據=院內查詢`。
4. CLI：`update` 子命令在環境變數 `FORMULARY_LOOKUP_URL` 有設定時，傳入 `lambda: hospital_lookup.fetch(url)`；沒設定則不傳。stdout 的 JSON 加入 `lookup` 狀態（ok／failed／unused），不得印出網址。
5. `.github/workflows/refresh-data.yml` 的 "Update private mapping and license priority" 步驟加入 env `FORMULARY_LOOKUP_URL: ${{ secrets.FORMULARY_LOOKUP_URL }}`。其餘不動。
6. 測試（`tests/test_formulary_map.py` 或新增 `tests/test_hospital_lookup.py`，unittest，合成資料）：
   - `parse_results`：表頭略過；同碼多列時取使用中；空白與專案進口都能正確解析。
   - 新批價碼：查詢頁字號有效且品名相符 → 院內查詢。
   - 字號有效但品名不符 → 退回自動比對，並加註「與品名不符」。
   - 字號註銷或不存在 → 退回自動比對並加註。
   - 專案進口加上自動比對為待確認 → 無藥證。
   - lookup 拋錯 → `report["lookup"]=="failed"`，結果與不傳 lookup 時相同。
   - 沒有新批價碼 → lookup 不被呼叫。
   - 既有列不受影響。
   - workflow guard：`FORMULARY_LOOKUP_URL` 只出現在 `secrets.` 參照中；repo 內追蹤的檔案（`git ls-files`）不得出現院內查詢頁的主機名稱。測試中以字串拼接組出主機名稱關鍵字（`"tzu" + "chi"`），避免測試檔本身含有該字串。
7. 更新 `docs/develog.md` 的 Completed Work、`CHANGELOG.md`（簡短），以及 spec 的「自動比對」段：補上「先查院內查詢頁」這一步。

## 驗收

```
python3 -m unittest discover -s tests -q
```

完成時回報：改了哪些檔、測試結果、任何偏離本任務書之處。
