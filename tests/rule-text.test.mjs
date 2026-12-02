import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";
import { ruleBlocks, ruleLineKind } from "../web/rule-text.js";
import { validateRules } from "../web/nhi-data.js";

test("classic rule formatter retains every original character and clause indentation level", () => {
  const source = "9.1. 原文標題\r\n1. 第一項\r\n延續英文 drug\nname 及原文。\n(1) 第二層\nⅠ. 第三層\nA. 同層\n\n一、另一條\n（2）子條\n";
  const blocks = ruleBlocks(source);
  assert.equal(blocks.map(block => block.text).join(""), source);
  assert.deepEqual(blocks.map(block => block.kind), ["chapter-title", "section", "subsection", "detail", "detail", "section", "subsection"]);
  assert.ok(blocks[1].text.includes("drug\nname"), "Line wrapping must not insert or replace whitespace");
  for (const value of ["", " \n\t ", "未編號\n第二段\n", '<img src=x onerror=alert(1)>。事前審查原文。']) {
    assert.equal(ruleBlocks(value).map(block => block.text).join(""), value);
  }
  for (const dose of ["2.5毫克", "2.5 mg", "8.1~7項", "第3.2節", "0.2×（___）"]) assert.equal(ruleLineKind(dose), "");
});

test("classic formatter preserves all stored fixture rule text verbatim", async () => {
  const payload = JSON.parse(await readFile(new URL("./fixtures/nhi/rules.json", import.meta.url), "utf8"));
  for (const chapter of Object.values(payload.chapters)) {
    assert.equal(ruleBlocks(chapter.text).map(block => block.text).join(""), chapter.text);
  }
});

test("parent fallback metadata is validated without changing the parent's original text", async () => {
  const payload = JSON.parse(await readFile(new URL("./fixtures/nhi/rules.json", import.meta.url), "utf8"));
  const original = payload.chapters["1.1"].text;
  payload.chapters["1.1.9"] = { ...payload.chapters["1.1"], matchedChapter: "1.1" };
  assert.equal(validateRules(payload).chapters["1.1.9"].text, original);
  payload.chapters["1.1.9"].matchedChapter = "1.10";
  assert.throws(() => validateRules(payload), /原文缺漏/u);
});
