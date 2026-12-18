import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";
import { QUICK_CHAPTERS, sectionTitle, splitLabelText } from "../web/label-text.js";

test("splits original numbering without changing a single source character", () => {
  const source = "前言。2.1 轉移性乳癌\r\n原文內容。(1) 第一項。 （1）第二項。1. 第三項。一、第四項。5.1 警語\n警語原文。";
  const parts = splitLabelText(source);
  assert.equal(parts.map(part => part.text).join(""), source);
  assert.deepEqual(parts.filter(part => part.marker).map(part => part.marker), ["2.1", "(1)", "（1）", "1.", "一、", "5.1"]);
  assert.deepEqual(parts.filter(part => part.heading).map(part => part.text.trim()), ["2.1 轉移性乳癌", "5.1 警語"]);
});

test("decimal doses and section references stay intact; hostile text remains literal", () => {
  const source = '每次 2.5 mg、0.9% 或 1.5毫克。參閱 5.1 節與 2.1項。<script>alert(1)</script>\n\n（1）原文。';
  const parts = splitLabelText(source);
  assert.deepEqual(parts.filter(part => part.marker).map(part => part.marker), ["（1）"]);
  assert.equal(parts.map(part => part.text).join(""), source);
  for (const value of ["", " \n\t ", "未編號\n第二段\n", "12.3.4 小標題\n原文。", "10. 項目\n二十一、項目"]) {
    assert.equal(splitLabelText(value).map(part => part.text).join(""), value);
  }
});

test("all existing sample sections keep their exact source text", async () => {
  for (const file of ["lookup-sample.json", "structured-real-sample.json"]) {
    const fixture = JSON.parse(await readFile(new URL(`./fixtures/${file}`, import.meta.url), "utf8"));
    for (const doc of fixture.documents) {
      for (const section of doc.sections) {
        const source = section.content_text || "";
        assert.equal(splitLabelText(source).map(part => part.text).join(""), source);
      }
    }
  }
});

test("cross-references, inline numbering and decimal doses never start an item", () => {
  const sources = [
    "…Herceptin IV與Herceptin SC相互轉換給藥的治療[見副作用/不良反應(8)]。 為了預防給藥錯誤…",
    "建議起始劑量為4毫克/公斤",
    "建議起始劑量為4毫克/公斤，見[見副作用/不良反應(8)]。",
    "反應(8)。第(2)項與第（2）項。",
    "每次 4.5 mg 或 2.1倍。4.5 mg；2.1倍。",
    "2.1 節。",
    "3.1項。",
    "參閱 2.1 標題與 1. 項目及 一、項目。CJK(1)與中文（1）。",
    "[2.1 標題]、【（1）項目】與(1. 項目)。",
  ];
  for (const source of sources) {
    const parts = splitLabelText(source);
    assert.equal(parts.length, 1, source);
    assert.equal(parts[0].marker, "", source);
    assert.equal(parts[0].text, source);
  }
  for (const marker of ["2.1", "(1)", "（1）", "1.", "一、"]) {
    for (const closing of ["]", "）", ")", "】", "、", "，", ",", "。", ";"]) {
      const source = `${marker}${closing} 原文。`;
      const parts = splitLabelText(source);
      assert.equal(parts.length, 1, source);
      assert.equal(parts[0].marker, "", source);
      assert.equal(parts[0].text, source);
    }
  }
});

test("numbered items require text start, line break or sentence punctuation", () => {
  for (const marker of ["2.1", "(1)", "（1）", "1.", "一、"]) {
    for (const boundary of ["", " \t", "前文\n", "前文\r\n  ", ...[..."。；;：:！？!?"].map(p => `前文${p} \t`)]) {
      for (const heading of [" 項目內容", "項目內容"]) {
        const source = `${boundary}${marker}${heading}`;
        const parts = splitLabelText(source);
        assert.deepEqual(parts.filter(part => part.marker).map(part => part.marker), [marker], source);
        assert.equal(parts.map(part => part.text).join(""), source);
      }
    }
  }
});

test("quick chapters match original titles/paths including renal and hepatic groups", () => {
  const get = label => QUICK_CHAPTERS.find(chapter => chapter.label === label).matches;
  assert.ok(get("用法用量").test(sectionTitle({ path: ["用法及用量", "成人"] }, 0)));
  assert.ok(get("特殊族群").test("腎功能不全"));
  assert.ok(get("特殊族群").test("肝功能不全"));
  assert.ok(get("特殊族群").test("特殊族群注意事項 › 懷孕"));
  assert.ok(get("警語").test("警語及注意事項 › 腎功能不全"));
  assert.equal(get("警語").test("特殊族群注意事項 › 懷孕"), false);
  assert.equal(sectionTitle({ number: "2", title: "用法用量" }, 0), "2 用法用量");
});

test("long unstructured paragraphs break only at complete Chinese sentences", () => {
  const source = "原文含 5.4 mg/kg 與 0.9%，請參閱第 3.1 節。".repeat(12);
  const parts = splitLabelText(source);
  assert.ok(parts.length > 1);
  assert.ok(parts.every(part => part.text.endsWith("。") && !part.marker));
  assert.equal(parts.map(part => part.text).join(""), source);
});
