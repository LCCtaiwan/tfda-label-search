import assert from "node:assert/strict";
import test from "node:test";
import { splitNhiItems, priorReviewSentences, highlightNhiSlice } from "../web/nhi-checklist.js";

function assertSlices(source, parts) {
  assert.equal(parts.map(part => part.text).join(""), source);
  for (const part of parts) assert.equal(part.text, source.slice(part.start, part.end));
}

test("NHI checklist slices every original numbering format without rewriting text", () => {
  const source = "1.1 原始章節\r\n前言。\n1. 第一項。\n(1) 第二項；（1）第三項。①第四項。二十一、第五項。\n10．第六項。\n";
  const parts = splitNhiItems(source);
  assertSlices(source, parts);
  assert.deepEqual(parts.filter(part => part.marker).map(part => part.marker), ["1.", "(1)", "（1）", "①", "二十一、", "10．"]);
  assert.equal(parts[0].marker, "");
  assert.equal(parts[0].text, "1.1 原始章節\r\n前言。\n");
  for (const marker of ["1.", "(12)", "（3）", "①", "⑳", "一、"]) {
    for (const boundary of ["", " \t", "前言\n", "前言\r\n  ", "前言。 ", "前言："]) {
      const value = `${boundary}${marker}原文。`;
      const result = splitNhiItems(value);
      assertSlices(value, result);
      assert.deepEqual(result.filter(part => part.marker).map(part => part.marker), [marker]);
    }
  }
});

test("decimal doses, chapter headings and references never become NHI checklist items", () => {
  const sources = [
    "1.1 章號\n1.1.1 子章號\n3.2.1. 子章節\n第3.2節。請參閱 1.1 / 第3.2節。",
    "4.5 mg；2.1倍。\n0.9%\n1.1毫克。\n4. mg。",
    "每次 4.5 mg，需參閱第3.2節與(1)項。括號（1）只是內文。",
    "[1. 項目]與【（1）項目】。\n1.)參照。\n（1）。參照。",
    "未編號的條件。\n第二段\n", "", " \r\n\t ",
  ];
  for (const source of sources) {
    const parts = splitNhiItems(source);
    assertSlices(source, parts);
    assert.equal(parts.filter(part => part.marker).length, 0, source);
    if (source) assert.equal(parts.length, 1, "no list means the complete source is retained");
  }
});

test("NHI prior-review sentences detect both spellings and keep original sentence offsets", () => {
  const source = "9.26 標題\n一般條件。\n(1) 須事前審查，核准後使用。其餘原文。\n（2）須事前審核；不得省略原文！\n①一般條件。";
  const sentences = priorReviewSentences(source);
  assert.deepEqual(sentences.map(sentence => sentence.text), ["(1) 須事前審查，核准後使用。", "（2）須事前審核；不得省略原文！"]);
  for (const sentence of sentences) assert.equal(sentence.text, source.slice(sentence.start, sentence.end));
  assert.deepEqual(priorReviewSentences("一般條件，沒有相關關鍵字。"), []);
  assert.equal(priorReviewSentences("未標句號但須事前審查")[0].text, "未標句號但須事前審查");
  // Detection is literal, never an eligibility judgment or a paraphrase.
  assert.equal(priorReviewSentences("免事前審查。")[0].text, "免事前審查。");
});

test("sentence highlights intersect item slices and preserve decimals, punctuation and hostile text", () => {
  const source = '1.1 章節\n1. 原文 4.5 mg；(1) 須事前審查。\n(2) 無須改寫。\n（3）須事前審核。<img src=x onerror=alert(1)>';
  const sentences = priorReviewSentences(source);
  const parts = splitNhiItems(source);
  assertSlices(source, parts);
  for (const part of parts) {
    const slices = highlightNhiSlice(source, part.start, part.end, sentences);
    assert.equal(slices.map(slice => slice.text).join(""), part.text);
    if (part.text.includes("無須改寫")) assert.equal(slices.some(slice => slice.highlight), false);
  }
  assert.ok(sentences.some(sentence => sentence.text.includes("4.5 mg")));
  assert.equal(highlightNhiSlice(source, 0, source.length, []).map(slice => slice.text).join(""), source);
});

test("parent fallback metadata is validated without changing the parent's original text", async () => {
  const { readFile } = await import("node:fs/promises");
  const { validateRules } = await import("../web/nhi-data.js");
  const payload = JSON.parse(await readFile(new URL("./fixtures/nhi/rules.json", import.meta.url), "utf8"));
  const original = payload.chapters["1.1"].text;
  payload.chapters["1.1.9"] = { ...payload.chapters["1.1"], matchedChapter: "1.1" };
  assert.equal(validateRules(payload).chapters["1.1.9"].text, original);
  payload.chapters["1.1.9"].matchedChapter = "1.10";
  assert.throws(() => validateRules(payload), /原文缺漏/u);
});
