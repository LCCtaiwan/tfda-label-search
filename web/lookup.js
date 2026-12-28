const LEGACY_COLUMNS = Object.freeze([
  "license_no", "drug_name_zh", "drug_name_en", "ingredients", "nhi_codes", "atc_codes", "document_path",
]);
export const CATALOG_COLUMNS = Object.freeze([
  ...LEGACY_COLUMNS, "approved_indication", "indication_preview", "indication_path",
]);

export function normalized(value) {
  return String(value ?? "").normalize("NFKC").toLowerCase().trim();
}

// TFDA 公立醫療院所藥品使用情形（115 年 6 月）；IU 計價另核對 113 年 6 月使用量。
// 只供查找仿單，不增補藥證的 nhi_codes 或健保給付章節。
const report = "https://www.fda.gov.tw/tc/includes/GetFile.ashx?id=f639292295393405458&type=1";
const units = "https://www.fda.gov.tw/tc/includes/GetFile.ashx?id=f638626964027483801&type=1#page=28";
const labelReferences = new Map([
  ["A0386463EH", { license: "衛署藥製字第038646號", source: report }],
  ["B024648100", { license: "衛署藥輸字第024648號", source: report }],
  ["B024649100", { license: "衛署藥輸字第024649號", source: report }],
  ["B024740100", { license: "衛署藥輸字第024740號", source: report }],
  ["B024741100", { license: "衛署藥輸字第024741號", source: report }],
  ["KC00760299", { license: "衛署菌疫輸字第000760號", source: units }],
]);

export function labelReference(code, index) {
  if (!index?.exact || !index.items || Object.hasOwn(index.exact, code) || Object.hasOwn(index.items, code)) return null;
  return labelReferences.get(code) ?? null;
}

export function decodeCatalog(payload) {
  const legacy = JSON.stringify(payload?.columns) === JSON.stringify(LEGACY_COLUMNS);
  if (payload?.schema_version !== 2 || !Array.isArray(payload.rows)
    || (!legacy && JSON.stringify(payload.columns) !== JSON.stringify(CATALOG_COLUMNS))
    || payload.document_count !== payload.rows.length) throw new Error("藥品查詢索引格式錯誤");
  const columns = legacy ? LEGACY_COLUMNS : CATALOG_COLUMNS;
  const seen = new Set();
  return payload.rows.map(row => {
    if (!Array.isArray(row) || row.length !== columns.length
      || [0, 1, 2, 6, ...(legacy ? [] : [7, 8, 9])].some(i => typeof row[i] !== "string")
      || [3, 4, 5].some(i => !Array.isArray(row[i]) || row[i].some(value => typeof value !== "string"))
      || !row[0] || seen.has(row[0])
      || (row[6] && !/^data\/documents\/[a-f0-9]{20}\.json$/u.test(row[6]))
      || (!legacy && row[9] && !/^data\/indications\/[a-f0-9]{20}\.json$/u.test(row[9]))
      || (!legacy && row[9] && row[7])) {
      throw new Error("藥品查詢索引含無效或重複藥證");
    }
    seen.add(row[0]);
    return { approved_indication: "", indication_preview: "", indication_path: "",
      ...Object.fromEntries(columns.map((column, i) => [column, row[i]])) };
  });
}

function compact(value) {
  // Keep numeric ranges distinct from a single strength.
  return value.replace(/[\s\u2010\u2011-]+/gu,
    (gap, i, text) => /\d/u.test(text[i - 1]) && /\d/u.test(text[i + gap.length]) ? gap : "");
}

export function lookup(documents, rawQuery) {
  const query = normalized(rawQuery);
  if ([...query].length < 2 || [...query].length > 100) throw new Error("請輸入 2 到 100 個字元。");
  const term = compact(query);
  const loose = term.length >= 2 && /[a-z\p{Script=Han}]/u.test(term);
  return documents.map((document, position) => {
    const names = [document.drug_name_zh, document.drug_name_en].map(normalized);
    const codes = [document.license_no, ...document.nhi_codes].map(normalized);
    const words = [...names, ...document.ingredients.map(normalized)];
    const all = [...words, ...codes, ...document.atc_codes.map(normalized)];
    const rank = codes.includes(query) ? 0 : names.some(name => name.startsWith(query)) ? 1
      : all.some(value => value.includes(query)) ? 2
      : loose && words.some(word => compact(word).includes(term)) ? 3 : 4;
    return { document, rank, position };
  }).filter(item => item.rank < 4)
    .sort((a, b) => a.rank - b.rank || a.position - b.position).map(item => item.document);
}

export function officialUrl(number) {
  return `https://mcp.fda.gov.tw/im_detail_1/${encodeURIComponent(number)}`;
}

// Allow one insertion, deletion, substitution or adjacent transposition.
function near(a, b) {
  if (Math.abs(a.length - b.length) > 1 || a === b) return false;
  if (a.length > b.length) [a, b] = [b, a];
  let i = 0;
  while (i < a.length && a[i] === b[i]) i++;
  if (a.length < b.length) return a.slice(i) === b.slice(i + 1);
  return a.slice(i + 1) === b.slice(i + 1)
    || (a[i] === b[i + 1] && a[i + 1] === b[i] && a.slice(i + 2) === b.slice(i + 2));
}

// Suggestions never enter the license or reimbursement results automatically.
export function suggestions(documents, rawQuery) {
  const query = normalized(rawQuery);
  const chinese = /^\p{Script=Han}{3,12}$/u.test(query);
  if (!chinese && !/^[a-z]{5,40}$/u.test(query)) return [];
  const counts = new Map();
  const record = word => counts.set(word, (counts.get(word) ?? 0) + 1);
  for (const item of documents) {
    const fields = chinese ? [item.drug_name_zh, ...item.ingredients] : [item.drug_name_en, ...item.ingredients];
    for (const field of fields) {
      const words = normalized(field).match(chinese ? /\p{Script=Han}+/gu : /[a-z]+/gu) ?? [];
      for (const word of words) {
        if (chinese) {
          for (let i = 0; i <= word.length - query.length; i++) {
            const part = word.slice(i, i + query.length);
            if (near(query, part)) record(part);
          }
        } else if (near(query, word)) record(word);
      }
    }
  }
  // Prefer a shared beginning, then repeated spellings across the catalog.
  const prefix = word => Number(word.startsWith(query.slice(0, 2)));
  return [...counts.keys()].sort((a, b) => prefix(b) - prefix(a) || counts.get(b) - counts.get(a)).slice(0, 5);
}
