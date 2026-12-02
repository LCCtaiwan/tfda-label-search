const LEGACY_COLUMNS = Object.freeze([
  "license_no", "drug_name_zh", "drug_name_en", "ingredients", "nhi_codes", "atc_codes", "document_path",
]);
export const CATALOG_COLUMNS = Object.freeze([
  ...LEGACY_COLUMNS, "approved_indication", "indication_preview", "indication_path",
]);

export function normalized(value) {
  return String(value ?? "").normalize("NFKC").toLocaleLowerCase("en-US").trim();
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

export function lookup(documents, rawQuery) {
  const query = normalized(rawQuery);
  if ([...query].length < 2 || [...query].length > 100) throw new Error("請輸入 2 到 100 個字元。");
  return documents.map((document, position) => {
    const names = [document.drug_name_zh, document.drug_name_en].map(normalized);
    const codes = [document.license_no, ...document.nhi_codes].map(normalized);
    const all = [...names, ...codes, ...document.ingredients.map(normalized), ...document.atc_codes.map(normalized)];
    const rank = codes.includes(query) ? 0 : names.some(name => name.startsWith(query)) ? 1
      : all.some(value => value.includes(query)) ? 2 : 3;
    return { document, rank, position };
  }).filter(item => item.rank < 3)
    .sort((a, b) => a.rank - b.rank || a.position - b.position).map(item => item.document);
}

export function officialUrl(number) {
  return `https://mcp.fda.gov.tw/im_detail_1/${encodeURIComponent(number)}`;
}
