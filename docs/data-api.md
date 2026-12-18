# 靜態 JSON 資料說明

這些都是網站現有建置產物，路徑相對於網站根目錄；沒有新增伺服器 API。Power Automate 可用 HTTP GET 後解析 JSON，Power Apps 的讀取方式由院內自行配置。不送入病人資料。先檢查 HTTP 成功、`schema_version`、版本日期及欄位，讀取失敗不可當作空清單。

| 公開路徑 | 主要欄位／用途 |
| --- | --- |
| `data/catalog.json` | schema 2，`columns` 是欄名，`rows` 是依該順序排列的值陣列；欄位為 `license_no`、`drug_name_zh`、`drug_name_en`、`ingredients`（名稱陣列）、`nhi_codes`（代碼陣列）、`atc_codes`、`document_path`、`approved_indication`、`indication_preview`、`indication_path`。`document_count` 是藥證數。沒有條文全文。 |
| `data/indications/<id>.json` | 僅索引將超過 10 MB 時才產生所需的長文分檔。schema 1，`license_no`、`approved_indication`（完整原文）、`source_field:"適應症"`、`source_url`、`retrieved_at`。使用 catalog 的 `indication_path`，不要自行算檔名。僅展開時載入。 |
| `data/documents/<id>.json` | 請使用 catalog 的 `document_path`，不要自行算檔名。schema 1，`license_no`、`version`、`approved_at`、`source_kind`、`official_url`、`sections`；每章含 `number`、`title`、`path`、`content_text` 原文。選填的 `layout` 只記錄排版位置。表格格式無法還原時標記 `table_unformatted: true`。無結構化原文時路徑為空，不會產生文件。 |
| `data/nhi/index.json` | schema 1，`available`、`meta`、`items`、三個 `nhi_rules_*` 更新狀態欄位與 `missing_chapters`（保留版本缺少的新章號）。`items[健保碼]` 是去重對照陣列，每項含 `benefit_chapter`（品項檔原始章節欄）、`chapters`（章號陣列）、`rule_url`（原始官方連結）。空章號表示「健保品項檔未列給付規定章節」。多個歷史列可能對應同一代碼，不代表現行給付。 |
| `data/nhi/rules.json` | schema 1，`meta`、`chapters`；`chapters[章號]` 含 `title`、`text`（Word 擷取原文）與 `matchedChapter`。後者空字串表示精確章號，非空為回退的實際父章號；舊版 JSON 可能沒有此欄。只發布目錄內藥證用到的章節，一章只存一次；父章含其子章原文。未取得規定或無任何可發布章節時，不產生此檔；先看 index，不直接以 404 推論無限制。 |
| `data/manifest.json` | schema 1，`data_retrieved_at`（九來源快照日期）、`dataset_sha256`（藥品輸入指紋）、`document_count`、`section_count`、`source_inputs`、容量、`nhi_rules_version_date`、`indication_file_count`、`indication_file_bytes`、`indication_source_field`。健保獨立版本及雜湊請讀 `meta`，不以目錄指紋代替。 |
| `data/coverage.json` | schema 1，`document_count`、`searchable_text_documents`、`metadata_only_documents`；正式 release 另有日期失敗、待逐張補齊等涵蓋欄位。 |
| `data/release.json` | 正式 release 才有，schema 1，`app_revision`、`data_revision`、`official_snapshot_id`、`data_retrieved_at`、`coverage`、`site_size`、`source_hashes`、`nhi_rules_version_date` 與 `nhi_rules`（完整健保 meta）。 |
| `data/synonyms.json` | 既有人工審查詞表，只保留稽核，本查詢不展開同義詞。 |

健保 `meta` 含 `version`（民國版本）、`version_date`（西元 YYYY-MM-DD）、`retrieved_at`（成功擷取時間及時區）、`official_url`、`docx_url`、`pdf_url`、`docx_sha256`、`pdf_sha256`、來源大小／頁數、PDF 日期、章數／字元量，以及 `expected_chapter_count`、`parent_fallback_count`、`missing_chapters`。條文版本與擷取日期不同：官方未修法時版本可以不變。前端先用 catalog 查出藥證及健保碼，再讀 index 與 rules；章號去重後顯示章節卡。documents/<id>.json 只在使用者展開該藥證的「仿單全文」時讀取，普通 q／license 查詢不預抓。請核對兩檔的 `meta.version_date` 及 `meta.docx_sha256` 一致，缺檔／缺章必須報錯。跨更新讀到不同版本時重讀整組，避免混用。

C-044 起健保與仿單獨立更新。`data/release.json`、`data/manifest.json` 與 `data/nhi/index.json` 都有 `nhi_rules_status`、`nhi_rules_last_error`、`nhi_rules_last_checked_at`：`ready` 表示最近檢查成功，`failed` 表示最近失敗，錯誤原因與帶時區時間必須存在。有舊版時繼續發布該已驗證版本；首次失敗時 `available:false`、`meta:null`，不產生空 `rules.json`，仿單仍可正常發布。失敗時的資料空缺不可當作無給付限制。歷史版本無狀態紀錄則為 `unknown`，未提供任何健保輸入的離線建置為 `unavailable`，都不代表最近檢查成功。成功後錯誤欄為空字串。

data-state 另存 `nhi/status.json`（schema 1 加上述三欄），與 `nhi/rules.json` 分開保存。正式 workflow 以 `--nhi-status` 帶入此檔；它也納入 data-state 的容量與雜湊。規定版本日期仍代表目前顯示的舊／新條文版本，不以失敗檢查時間取代。輸出是輔助查閱，不代表符合給付、適用或可以互換。

容量（C-047，UTF-8 未壓縮）：README 小型 fixture catalog 1,890 bytes；114 張 E2E fixture catalog 18,185 bytes。本機已驗證九來源快照 `authorized-20260916-01`，以既有 22,494 張公開目錄輸入加入 `適應症` 原文後，catalog 為 6,455,636 bytes、適應症分檔 0 個／0 bytes，未超過 10,000,000 bytes。資料日期為 2026-09-16，這是離線容量量測，未執行新的官方下載或正式發布。較大資料的長文分檔仍計入既有網站總容量 900 MB 關卡；超限建置停止、保留上一版。


C-047 起從已驗證官方 `licenses.raw` 的 `適應症` 欄逐字發布 `approved_indication`。通常完整文字位於 catalog；若 `indication_path` 非空，`approved_indication` 為空、`indication_preview` 為原文前 80 個 Unicode 字元，完整原文在該分檔。三欄皆空才表示來源未提供。schema 2 的 `columns` 現為 10 欄，讀取端應以欄名對照；前端仍接受舊 7 欄。藥證劑型仍未另外發布。NHI index 也未發布有效起迄日期，不可由目前對照數量宣稱「符合健保日期條件」。


## 仿單段落與表格（C-055）

每筆排版資料依序為原文 UTF-16 起點、類型及選填數字。文字類型 `p`、`h` 取到下一筆起點或文末。容器 `ul`、`ol`、`li`、`table`、`tr`、`th`、`td` 以 `end` 結束。儲存格可帶行跨距、列跨距（rowspan、colspan），有序清單可帶起始值，項目可帶序號。相同起點能保留空儲存格。建站時由現有結構化來源比對文字後產生，不發布來源 HTML 或其樣式。舊檔無此欄位仍能顯示。
