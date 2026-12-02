import assert from "node:assert/strict";
import test from "node:test";
import { lookup, normalized, decodeCatalog, CATALOG_COLUMNS } from "../web/lookup.js";

const drug = (license_no, drug_name_en, ingredients = [], nhi_codes = [], atc_codes = []) => ({
  license_no, drug_name_zh: "中文藥", drug_name_en, ingredients, nhi_codes, atc_codes, document_path: "",
});

test("lookup ranks exact license/NHI, then name prefix, then contains, with stable ties", () => {
  const rows = [drug("其他", "Other", ["BETA"]), drug("前綴", "Beta tablets"),
    drug("健保", "Else", [], ["BETA"]), drug("BETA", "Else"), drug("包含", "Alpha Beta")];
  assert.deepEqual(lookup(rows, "ＢＥＴＡ").map(item => item.license_no), ["健保", "BETA", "前綴", "其他", "包含"]);
  assert.equal(normalized(" ＡｂＣ１２ "), "abc12");
  assert.deepEqual(lookup([drug("許可證", "Name", [], [], ["L01AA01"])], "ｌ０１"), [drug("許可證", "Name", [], [], ["L01AA01"])]);
});

test("lookup treats spaces as name text, checks length, and never searches label content", () => {
  assert.equal(lookup([drug("證", "Drug Name")], "drug name").length, 1);
  assert.equal(lookup([drug("證", "Drug Name")], "Name Drug").length, 0);
  assert.throws(() => lookup([], "ａ"), /2 到 100/u);
  assert.throws(() => lookup([], "a".repeat(101)), /2 到 100/u);
  const row = { ...drug("證", "Drug"), sections: [{ content_text: "肝損傷" }] };
  assert.equal(lookup([row], "肝損傷").length, 0);
});

test("compact catalog rejects duplicate licenses and unsafe document paths", () => {
  const row = ["證", "中", "English", [], [], [], "", "", "", ""];
  const payload = { schema_version: 2, columns: CATALOG_COLUMNS, document_count: 1, rows: [row] };
  assert.equal(decodeCatalog(payload)[0].license_no, "證");
  assert.throws(() => decodeCatalog({ ...payload, document_count: 2, rows: [row, row] }), /重複/u);
  assert.throws(() => decodeCatalog({ ...payload, rows: [[...row.slice(0, 6), "https://example.com", ...row.slice(7)]] }), /無效/u);
});


test("catalog supports legacy columns and rejects unsafe indication paths", () => {
  const legacy = { schema_version: 2, columns: CATALOG_COLUMNS.slice(0, 7), document_count: 1,
    rows: [["證", "中", "English", [], [], [], ""]] };
  assert.equal(decodeCatalog(legacy)[0].approved_indication, "");
  const row = ["證", "中", "English", [], [], [], "", "", "原文", "https://evil.example/text.json"];
  assert.throws(() => decodeCatalog({ ...legacy, columns: CATALOG_COLUMNS, rows: [row] }), /無效/u);
  const item = { ...drug("證", "Drug"), approved_indication: "肝損傷", indication_preview: "肝損傷" };
  assert.deepEqual(lookup([item], "肝損傷"), [], "Approved indications must not change lookup matching");
});
