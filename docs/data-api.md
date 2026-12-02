# 靜態 JSON 資料說明

這些都是網站現有建置產物，路徑相對於網站根目錄；沒有新增伺服器 API。Power Automate 可用 HTTP GET 後解析 JSON，Power Apps 的讀取方式由院內自行配置。不送入病人資料。先檢查 HTTP 成功、`schema_version`、版本日期及欄位，讀取失敗不可當作空清單。

| 公開路徑 | 主要欄位／用途 |
| --- | --- |
| `data/catalog.json` | schema 2，`columns` 是欄名，`rows` 是依該順序排列的值陣列；欄位為 `license_no`、`drug_name_zh`、`drug_name_en`、`ingredients`（名稱陣列）、`nhi_codes`（代碼陣列）、`atc_codes`、`document_path`。`document_count` 是藥證數。沒有條文全文。 |
| `data/documents/<id>.json` | 請使用 catalog 的 `document_path`，不要自行算檔名。schema 1，`license_no`、`version`、`approved_at`、`source_kind`、`official_url`、`sections`；每章含 `number`、`title`、`path`、`content_text` 原文。無結構化原文時路徑為空，不會產生文件。 |
| `data/nhi/index.json` | schema 1，`available`、`meta`、`items`、三個 `nhi_rules_*` 更新狀態欄位與 `missing_chapters`（保留版本缺少的新章號）。`items[健保碼]` 是去重對照陣列，每項含 `benefit_chapter`（品項檔原始章節欄）、`chapters`（章號陣列）、`rule_url`（原始官方連結）。空章號表示「健保品項檔未列給付規定章節」。多個歷史列可能對應同一代碼，不代表現行給付。 |
| `data/nhi/rules.json` | schema 1，`meta`、`chapters`；`chapters[章號]` 含 `title`、`text`（Word 擷取原文）與 `matchedChapter`。後者空字串表示精確章號，非空為回退的實際父章號；舊版 JSON 可能沒有此欄。只發布目錄內藥證用到的章節，一章只存一次；父章含其子章原文。未取得規定或無任何可發布章節時，不產生此檔；先看 index，不直接以 404 推論無限制。 |
| `data/manifest.json` | schema 1，`data_retrieved_at`（九來源快照日期）、`dataset_sha256`（藥品輸入指紋）、`document_count`、`section_count`、`source_inputs`、容量、`nhi_rules_version_date`。健保獨立版本及雜湊請讀 `meta`，不以目錄指紋代替。 |
| `data/coverage.json` | schema 1，`document_count`、`searchable_text_documents`、`metadata_only_documents`；正式 release 另有日期失敗、待逐張補齊等涵蓋欄位。 |
| `data/release.json` | 正式 release 才有，schema 1，`app_revision`、`data_revision`、`official_snapshot_id`、`data_retrieved_at`、`coverage`、`site_size`、`source_hashes`、`nhi_rules_version_date` 與 `nhi_rules`（完整健保 meta）。 |
| `data/synonyms.json` | 既有人工審查詞表，只保留稽核，本查詢不展開同義詞。 |

健保 `meta` 含 `version`（民國版本）、`version_date`（西元 YYYY-MM-DD）、`retrieved_at`（成功擷取時間及時區）、`official_url`、`docx_url`、`pdf_url`、`docx_sha256`、`pdf_sha256`、來源大小／頁數、PDF 日期、章數／字元量，以及 `expected_chapter_count`、`parent_fallback_count`、`missing_chapters`。條文版本與擷取日期不同：官方未修法時版本可以不變。前端先讀 catalog 的健保碼，再讀 index 與 rules，最多額外兩次 GET；章號去重後顯示。請核對兩檔的 `meta.version_date` 及 `meta.docx_sha256` 一致，缺檔／缺章必須報錯。跨更新讀到不同版本時重讀整組，避免混用。

C-044 起健保與仿單獨立更新。`data/release.json`、`data/manifest.json` 與 `data/nhi/index.json` 都有 `nhi_rules_status`、`nhi_rules_last_error`、`nhi_rules_last_checked_at`：`ready` 表示最近檢查成功，`failed` 表示最近失敗，錯誤原因與帶時區時間必須存在。有舊版時繼續發布該已驗證版本；首次失敗時 `available:false`、`meta:null`，不產生空 `rules.json`，仿單仍可正常發布。失敗時的資料空缺不可當作無給付限制。歷史版本無狀態紀錄則為 `unknown`，未提供任何健保輸入的離線建置為 `unavailable`，都不代表最近檢查成功。成功後錯誤欄為空字串。

data-state 另存 `nhi/status.json`（schema 1 加上述三欄），與 `nhi/rules.json` 分開保存。正式 workflow 以 `--nhi-status` 帶入此檔；它也納入 data-state 的容量與雜湊。規定版本日期仍代表目前顯示的舊／新條文版本，不以失敗檢查時間取代。輸出是輔助查閱，不代表符合給付、適用或可以互換。

容量：本次 README 小型 fixture 建置的 catalog 約 0.8 KB、健保 index 703 bytes、rules 743 bytes；114 張 E2E fixture 的目錄約 16.1 KB、健保 index 917 bytes、rules 743 bytes，均為 UTF-8 未壓縮值，以本次實際測量為準。這不能估出全臺條文大小；本輪讀取提供的本機真實檔案，545 章找到 544 章，因缺 7.1 停止，沒有新規定 JSON 可量測。既有 22,494 張目錄歷史量測約 3.83 MB，新增條文不放進該索引。正式健保容量約為「去重映射 JSON + 用到的章節 UTF-8 bytes + metadata」；父子章節同時被引用會保留其完整文字，可能重複內容。首次授權建置後再量測，仍受網站總容量 900 MB 關卡保護。
