import assert from "node:assert/strict";
import test from "node:test";
import { lookup, normalized, suggestions, decodeCatalog, CATALOG_COLUMNS, labelReference } from "../web/lookup.js";

const drug = (license_no, drug_name_en, ingredients = [], nhi_codes = [], atc_codes = []) => ({
  license_no, drug_name_zh: "中文藥", drug_name_en, ingredients, nhi_codes, atc_codes, document_path: "",
});

test("僅用完整代碼補查指定藥證，官方紀錄及效期限制優先", () => {
  const empty = { exact: {}, items: {} };
  for (const [code, license] of [
    ["A0386463EH", "衛署藥製字第038646號"], ["B024648100", "衛署藥輸字第024648號"],
    ["B024649100", "衛署藥輸字第024649號"], ["B024740100", "衛署藥輸字第024740號"],
    ["B024741100", "衛署藥輸字第024741號"], ["KC00760299", "衛署菌疫輸字第000760號"],
  ]) {
    assert.equal(labelReference(code, empty).license, license);
    assert.equal(new URL(labelReference(code, empty).source).hostname, "www.fda.gov.tw");
    assert.equal(labelReference(code, { exact: { [code]: { license: "" } }, items: {} }), null);
    assert.equal(labelReference(code, { exact: {}, items: { [code]: [] } }), null);
    assert.equal(labelReference(code, { items: {} }), null);
  }
  for (const code of ["KC00760209", "B02464810", "B024648101", "TPN0000000"]) {
    assert.equal(labelReference(code, empty), null);
  }
});

test("lookup ranks exact license/NHI, then name prefix, then contains, with stable ties", () => {
  const rows = [drug("其他", "Other", ["BETA"]), drug("前綴", "Beta tablets"),
    drug("健保", "Else", [], ["BETA"]), drug("BETA", "Else"), drug("包含", "Alpha Beta")];
  assert.deepEqual(lookup(rows, "ＢＥＴＡ").map(item => item.license_no), ["健保", "BETA", "前綴", "其他", "包含"]);
  assert.equal(normalized(" ＡｂＣ１２ "), "abc12");
  assert.deepEqual(lookup([drug("許可證", "Name", [], [], ["L01AA01"])], "ｌ０１"), [drug("許可證", "Name", [], [], ["L01AA01"])]);
});

test("lookup preserves word order, checks length, and never searches label content", () => {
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

test("loose spelling applies to names and ingredients after literal matches, never to codes or numeric ranges", () => {
  const spaced = drug("A-BC", "Al-pha Drug 1-2mg", ["Test Ingredient"], ["J000000001"], ["A01AA01"]);
  const literal = drug("B", "AlphaDrug");
  assert.deepEqual(lookup([spaced, literal], "ＡｌｐｈａＤｒｕｇ"), [literal, spaced]);
  assert.deepEqual(lookup([spaced], "a lph-a"), [spaced]);
  assert.deepEqual(lookup([spaced], "test-ingredient"), [spaced]);
  assert.deepEqual(lookup([spaced], "中 文藥"), [spaced]);
  for (const q of ["ABC", "J0000 00001", "A01-AA01", "12mg", "p-"]) {
    assert.deepEqual(lookup([spaced], q), []);
  }
});

test("misspellings produce separate, deduplicated suggestions, without guessing codes or short strings", () => {
  const rows = [drug("證", "ALPHA", ["Ingredient"]), drug("另", "Alpha")];
  for (const q of ["alpah", "alphaa", "alhpa", "alphx"]) {
    assert.deepEqual(lookup(rows, q), []);
    assert.deepEqual(suggestions(rows, q), ["alpha"]);
  }
  assert.deepEqual(suggestions(rows, "ingrdient"), ["ingredient"]);
  assert.deepEqual(suggestions(rows, "中文要"), ["中文藥"]);
  for (const q of ["中藥", "alpa", "alpha1", "A000000001", "A01AA01", "alxyz"]) {
    assert.deepEqual(suggestions(rows, q), []);
  }
  const similar = [..."bcdefg"].map(c => drug(c, "alph" + c));
  assert.deepEqual(suggestions([...similar, ...rows], "alphx"), ["alpha", "alphb", "alphc", "alphd", "alphe"]);
});
