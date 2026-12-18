import { createHash } from "node:crypto";
import { cp, mkdir, readFile, rename, rm, stat, writeFile } from "node:fs/promises";
import path from "node:path";
import process from "node:process";
import { chapterTokens, validateRules, validateNhiStatus } from "../web/nhi-data.js";
import { CATALOG_COLUMNS } from "../web/lookup.js";

import { validateFile as validateSynonymFile } from "./validate-synonyms.mjs";

const LOOKUP_LIMIT_BYTES = 10_000_000;
const GENERATED_MARKER = ".tfda-label-search-generated";
const OFFICIAL_EVENT_TYPES = new Set([
  "recall",
  "safety_alert",
  "risk_management",
  "shortage_with_alternative",
  "shortage_without_alternative",
]);
const MAX_EVENT_TITLE_CHARS = 1000;
const MAX_EVENT_STATUS_CHARS = 2000;

function parseArgs(argv) {
  const options = { inputs: [], output: "site", synonyms: "config/synonyms.json" };
  for (let index = 0; index < argv.length; index += 1) {
    const value = argv[index];
    if (value === "--input") options.inputs.push(argv[++index]);
    else if (value === "--nhi-status") options.nhiStatus = argv[++index];
    else if (value === "--nhi-rules") options.nhiRules = argv[++index];
    else if (value === "--output") options.output = argv[++index];
    else if (value === "--synonyms") options.synonyms = argv[++index];
    else throw new Error(`未知參數：${value}`);
  }
  if (!options.inputs.length || options.inputs.some((item) => !item)) {
    throw new Error("至少需要一個 --input 結構化仿單 JSON");
  }
  if (!options.output || !options.synonyms) throw new Error("--output 與 --synonyms 不可為空");
  return options;
}

function stableId(...parts) {
  return createHash("sha256").update(parts.join("\u001f"), "utf8").digest("hex").slice(0, 20);
}

function plain(value) {
  return typeof value === "string" ? value.trim() : "";
}

function officialUrl(licenseNo) {
  return `https://mcp.fda.gov.tw/im_detail_1/${encodeURIComponent(licenseNo)}`;
}

function stringList(value) {
  return Array.isArray(value) ? [...new Set(value.map(plain).filter(Boolean))] : [];
}

function validCalendarDate(value) {
  if (!/^\d{4}-\d{2}-\d{2}$/u.test(value)) return false;
  const parsed = new Date(`${value}T00:00:00Z`);
  return !Number.isNaN(parsed.valueOf()) && parsed.toISOString().slice(0, 10) === value;
}

function officialEventSourceUrl(value, sourcePath) {
  let url;
  try {
    url = new URL(plain(value));
  } catch {
    throw new Error(`${sourcePath} 含無效的 TFDA 事件來源網址`);
  }
  if (
    url.protocol !== "https:"
    || url.hostname !== "data.fda.gov.tw"
    || url.username
    || url.password
    || !["", "443"].includes(url.port)
  ) {
    throw new Error(`${sourcePath} 的事件來源不是 TFDA 開放資料 HTTPS 網址`);
  }
  return url.href;
}

function officialEvents(value, sourcePath) {
  if (value == null) return [];
  if (!Array.isArray(value)) throw new Error(`${sourcePath} 的 official_events 必須是清單`);
  const result = [];
  const seen = new Set();
  for (const raw of value) {
    const eventType = plain(raw?.event_type);
    const publishedOn = plain(raw?.published_on);
    const title = plain(raw?.title);
    const status = plain(raw?.status);
    if (!OFFICIAL_EVENT_TYPES.has(eventType)) {
      throw new Error(`${sourcePath} 含未知的 TFDA 事件類型：${eventType || "空白"}`);
    }
    if (publishedOn && !validCalendarDate(publishedOn)) {
      throw new Error(`${sourcePath} 的 TFDA 事件日期格式錯誤`);
    }
    if (
      [...title].length > MAX_EVENT_TITLE_CHARS
      || [...status].length > MAX_EVENT_STATUS_CHARS
    ) {
      throw new Error(`${sourcePath} 的 TFDA 事件標題或狀態過長`);
    }
    const sourceUrl = officialEventSourceUrl(raw?.source_url, sourcePath);
    const key = [eventType, publishedOn, title, status, sourceUrl].join("\u001f");
    if (seen.has(key)) continue;
    seen.add(key);
    result.push({ event_type: eventType, published_on: publishedOn, title, status, source_url: sourceUrl });
  }
  return result;
}

function officialNhiUrl(value, allowedHost, field, sourcePath) {
  const raw = plain(value);
  if (!raw) return "";
  let url;
  try {
    url = new URL(raw);
  } catch {
    throw new Error(`${sourcePath} 含無效的${field}網址`);
  }
  if (
    url.protocol !== "https:"
    || !(Array.isArray(allowedHost) ? allowedHost : [allowedHost]).includes(url.hostname)
    || url.username
    || url.password
    || !["", "443"].includes(url.port)
  ) {
    throw new Error(`${sourcePath} 的${field}網址不是指定的官方 HTTPS 網址`);
  }
  return url.href;
}

function safeNhiItems(value, sourcePath) {
  if (value == null) return [];
  if (!Array.isArray(value)) throw new Error(`${sourcePath} 的 nhi_items 必須是清單`);
  return value.map((item) => {
    const safe = {
      code: plain(item?.code ?? item?.nhi_code),
      atc_code: plain(item?.atc_code),
      benefit_chapter: plain(item?.benefit_chapter),
      specification: plain(item?.specification),
      price: plain(item?.price),
      effective_from: plain(item?.effective_from),
      effective_until: plain(item?.effective_until),
      company: plain(item?.company),
      dosage_form: plain(item?.dosage_form),
      item_url: officialNhiUrl(item?.item_url, "lmspiq.fda.gov.tw", "官方藥品資料", sourcePath),
      rule_url: officialNhiUrl(item?.rule_url, ["info.nhi.gov.tw", "www.nhi.gov.tw"], "健保給付規定", sourcePath),
    };
    if (!safe.code) throw new Error(`${sourcePath} 含缺少健保碼的健保品項`);
    for (const field of ["effective_from", "effective_until"]) {
      if (safe[field] && !validCalendarDate(safe[field])) {
        throw new Error(`${sourcePath} 的健保有效日期格式錯誤`);
      }
    }
    if (safe.effective_from && safe.effective_until && safe.effective_from > safe.effective_until) {
      throw new Error(`${sourcePath} 的健保有效日期順序錯誤`);
    }
    if ([safe.code, safe.atc_code, safe.benefit_chapter, safe.specification, safe.price,
      safe.company, safe.dosage_form].some((field) => [...field].length > 500)) {
      throw new Error(`${sourcePath} 的健保欄位過長`);
    }
    return safe;
  });
}

function validatePayload(payload, sourcePath) {
  if (!payload || payload.schema_version !== 1 || !Array.isArray(payload.documents)) {
    throw new Error(`${sourcePath} 不是支援的結構化仿單 JSON`);
  }
  if (payload.document_count !== payload.documents.length) {
    throw new Error(`${sourcePath} 的 document_count 與 documents 數量不同`);
  }
  for (const document of payload.documents) {
    if (!plain(document.license_no) || !Array.isArray(document.sections)) {
      throw new Error(`${sourcePath} 含有缺少藥證或章節的文件`);
    }
    if (!["tfda_structured_insert", "metadata_only", "no_document",
      "synthetic_test_fixture", "synthetic_capacity_fixture"].includes(document.source_kind)) {
      throw new Error(`${sourcePath} 含非結構化仿單來源：${document.source_kind}`);
    }
  }
}

async function exists(filePath) {
  try {
    await stat(filePath);
    return true;
  } catch (error) {
    if (error?.code === "ENOENT") return false;
    throw error;
  }
}

async function assertReplaceable(outputPath) {
  if (!(await exists(outputPath))) return;
  if (!(await exists(path.join(outputPath, GENERATED_MARKER)))) {
    throw new Error(`拒絕覆蓋未標記為本專案產物的目錄：${outputPath}`);
  }
}

async function build({ inputs, output, synonyms, nhiRules, nhiStatus }) {
  const outputPath = path.resolve(output);
  const tempPath = `${outputPath}.tmp-${process.pid}`;
  await assertReplaceable(outputPath);
  await rm(tempPath, { recursive: true, force: true });
  try {
    await mkdir(path.join(tempPath, "data", "documents"), { recursive: true });
    await cp(path.resolve("web"), tempPath, { recursive: true });
    // Retain the existing reviewed-vocabulary audit, without search expansion.
    const safeSynonyms = await validateSynonymFile(synonyms);
    await writeFile(path.join(tempPath, "data/synonyms.json"), JSON.stringify(safeSynonyms));
    const current = new Map();
    const sourceInputs = [];
    for (const input of inputs) {
      const sourceText = await readFile(path.resolve(input), "utf8");
      const payload = JSON.parse(sourceText);
      validatePayload(payload, input);
      sourceInputs.push({ name: path.basename(input),
        sha256: createHash("sha256").update(sourceText, "utf8").digest("hex"),
        retrieved_at: plain(payload.retrieved_at) });
      for (const document of payload.documents) {
        const number = plain(document.license_no);
        if (current.has(number)) throw new Error(`重複藥證：${number}；每張藥證只能發布最新一版`);
        current.set(number, document);
      }
    }
    const rules = nhiRules ? validateRules(JSON.parse(await readFile(nhiRules, "utf8"))) : null;
    const nhiResult = nhiStatus ? validateNhiStatus(JSON.parse(await readFile(nhiStatus, "utf8")))
      : { nhi_rules_status: rules ? "unknown" : "unavailable", nhi_rules_last_error: "", nhi_rules_last_checked_at: "" };
    if (!rules && nhiResult.nhi_rules_status === "ready") throw new Error("健保狀態顯示成功但條文缺檔");
    const nhiIndex = { schema_version: 1, available: Boolean(rules), meta: rules?.meta ?? null, ...nhiResult, items: {} };
    const usedChapters = {};
    const missingChapters = new Set();
    const rows = [];
    let sectionCount = 0;
    let textCount = 0;
    let labelBytes = 0;
    for (const [number, document] of [...current].sort(([a], [b]) => a.localeCompare(b))) {
      // Validate source enrichment; publish NHI mapping separately from the catalog.
      officialEvents(document.official_events, number);
      for (const type of stringList(document.event_types)) {
        if (!OFFICIAL_EVENT_TYPES.has(type)) throw new Error(`${number} 含未知的 TFDA 事件類型：${type}`);
      }
      const nhi = safeNhiItems(document.nhi_items, number);
      for (const item of nhi) {
        const chapters = chapterTokens(item.benefit_chapter);
        const entry = { benefit_chapter: item.benefit_chapter, chapters, rule_url: item.rule_url };
        const entries = nhiIndex.items[item.code] ??= [];
        if (!entries.some(old => JSON.stringify(old) === JSON.stringify(entry))) entries.push(entry);
        if (rules) for (const number of chapters) {
          if (!rules.chapters[number]?.text?.trim()) {
            if (nhiResult.nhi_rules_status === "failed") { missingChapters.add(number); continue; }
            throw new Error(`健保規定缺少章節：${number}；保留上一版網站`);
          }
          usedChapters[number] = rules.chapters[number];
        }
      }
      const ingredients = stringList((document.ingredients ?? []).map(item => item?.name ?? item?.ingredient_name));
      const hasText = !["metadata_only", "no_document"].includes(document.source_kind)
        && document.sections.some(section => plain(section.content_text));
      const documentPath = hasText ? `data/documents/${stableId(number)}.json` : "";
      if (hasText) {
        const safe = {
          schema_version: 1, license_no: number,
          version: plain(document.version), approved_at: plain(document.approved_at),
          source_kind: plain(document.source_kind), official_url: officialUrl(number),
          sections: document.sections.map(section => ({
            number: plain(section.number), title: plain(section.title),
            path: Array.isArray(section.path) ? section.path.map(plain).filter(Boolean) : [],
            content_text: typeof section.content_text === "string" ? section.content_text : "",
            ...(section.table_unformatted === true ? { table_unformatted: true } : {}),
            ...(Array.isArray(section.layout) ? { layout: section.layout } : {}),
          })),
        };
        const serialized = `${JSON.stringify(safe)}\n`;
        await writeFile(path.join(tempPath, documentPath), serialized, "utf8");
        labelBytes += Buffer.byteLength(serialized);
        sectionCount += safe.sections.length;
        textCount += 1;
      }
      rows.push([number, plain(document.drug_name_zh), plain(document.drug_name_en),
        ingredients, stringList(nhi.map(item => item.code)),
        stringList(nhi.map(item => item.atc_code)), documentPath,
        document.approved_indication == null ? "" : document.approved_indication, "", ""]);
      if (typeof rows.at(-1)[7] !== "string") throw new Error(`${number} 的 TFDA 核准適應症不是文字`);
    }
    const serializeCatalog = () => `${JSON.stringify({ schema_version: 2, columns: CATALOG_COLUMNS,
      document_count: rows.length, rows })}\n`;
    let catalog = serializeCatalog();
    let catalogBytes = Buffer.byteLength(catalog);
    const indicationFiles = [];
    if (catalogBytes > LOOKUP_LIMIT_BYTES) {
      // Only move enough large texts to fit the existing gate. Previews are exact
      // original prefixes; full external text is fetched only on explicit expand.
      const largestFirst = rows.filter(row => row[7].trim()).sort((a, b) => Buffer.byteLength(b[7]) - Buffer.byteLength(a[7]));
      for (const row of largestFirst) {
        if (catalogBytes <= LOOKUP_LIMIT_BYTES) break;
        const oldBytes = Buffer.byteLength(JSON.stringify(row));
        const original = row[7];
        const preview = Array.from(original).slice(0, 80).join("");
        const file = `data/indications/${stableId(row[0])}.json`;
        const candidate = [...row.slice(0, 7), "", preview, file];
        const newBytes = Buffer.byteLength(JSON.stringify(candidate));
        if (newBytes >= oldBytes) continue;
        row.splice(7, 3, "", preview, file);
        indicationFiles.push({ file, payload: { schema_version: 1, license_no: row[0],
          approved_indication: original, source_field: "適應症",
          source_url: "https://data.fda.gov.tw/data/opendata/export/36/json",
          retrieved_at: sourceInputs.map(item => item.retrieved_at).filter(Boolean).sort().at(-1) ?? "" } });
        catalogBytes += newBytes - oldBytes;
      }
      catalog = serializeCatalog();
      catalogBytes = Buffer.byteLength(catalog);
    }
    if (catalogBytes > LOOKUP_LIMIT_BYTES) throw new Error(`精簡查詢索引 ${catalogBytes} bytes 超過 10 MB；請先分片再發布`);
    let indicationFileBytes = 0;
    if (indicationFiles.length) await mkdir(path.join(tempPath, "data/indications"), { recursive: true });
    for (const { file, payload } of indicationFiles) {
      const serialized = `${JSON.stringify(payload)}\n`;
      await writeFile(path.join(tempPath, file), serialized);
      indicationFileBytes += Buffer.byteLength(serialized);
    }
    const manifest = {
      schema_version: 1, built_at: new Date().toISOString(),
      data_retrieved_at: sourceInputs.map(item => item.retrieved_at).filter(Boolean).sort().at(-1) ?? "",
      dataset_sha256: createHash("sha256").update(sourceInputs.map(item => item.sha256).join("\n")).digest("hex"),
      document_count: rows.length, section_count: sectionCount,
      source_files: inputs.map(item => path.basename(item)), source_inputs: sourceInputs,
      ...nhiResult,
      nhi_rules_version_date: rules?.meta.version_date ?? "",
      lookup_index_bytes: catalogBytes, structured_label_bytes: labelBytes,
      indication_file_count: indicationFiles.length, indication_file_bytes: indicationFileBytes,
      indication_source_field: "適應症",
      mean_structured_label_bytes: textCount ? labelBytes / textCount : 0,
    };
    const coverage = { schema_version: 1, document_count: rows.length,
      searchable_text_documents: textCount, metadata_only_documents: rows.length - textCount };
    await mkdir(path.join(tempPath, "data/nhi"), { recursive: true });
    nhiIndex.missing_chapters = [...missingChapters];
    await writeFile(path.join(tempPath, "data/nhi/index.json"), JSON.stringify(nhiIndex));
    await writeFile(path.join(tempPath, "data/nhi/word-history.json"), "[]");
    if (Object.keys(usedChapters).length) {
      await writeFile(path.join(tempPath, "data/nhi/rules.json"), JSON.stringify({
        schema_version: 1, meta: rules.meta, chapters: usedChapters,
      }));
    }
    await writeFile(path.join(tempPath, "data/catalog.json"), catalog);
    await writeFile(path.join(tempPath, "data/coverage.json"), JSON.stringify(coverage));
    await writeFile(path.join(tempPath, "data/manifest.json"), JSON.stringify(manifest));
    await writeFile(path.join(tempPath, GENERATED_MARKER), "generated by tfda-label-search\n");
    if (await exists(outputPath)) await rm(outputPath, { recursive: true });
    await rename(tempPath, outputPath);
    process.stdout.write(`${JSON.stringify({ output: outputPath, ...manifest })}\n`);
  } catch (error) {
    await rm(tempPath, { recursive: true, force: true });
    throw error;
  }
}

try {
  await build(parseArgs(process.argv.slice(2)));
} catch (error) {
  process.stderr.write(`${error instanceof Error ? error.message : String(error)}\n`);
  process.exitCode = 1;
}
