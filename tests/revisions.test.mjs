import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { taipeiTime, validateNotices } from "../web/revisions.js";

const read = path => JSON.parse(readFileSync(new URL(path, import.meta.url), "utf8"));
test("藥品擷取時間跨 UTC 日期時使用台灣時間，無時區不可臆測", () => {
  assert.equal(taipeiTime("2026-12-14T17:47:32.954198+00:00"), "2026-12-15 01:47");
  assert.equal(taipeiTime("2026-12-14T17:47:32"), "");
  assert.equal(taipeiTime(undefined), "");
});
test("公開公告僅允許官方欄位且每章都保留前後對照", () => {
  const source = read("../config/nhi-notices.json");
  const { notices } = validateNotices(read("../web/nhi-revisions.json"));
  assert.equal(source.length, notices.length);
  for (const [i, n] of notices.entries()) {
    const { effective, changes, ...meta } = n;
    assert.deepEqual(meta, source[i]);
    assert.deepEqual(Object.keys(meta).sort(), "number topic posted issued chapters url pdf sha256".split(" ").sort());
    assert.deepEqual(changes.map(c => c.chapter).sort(), [...n.chapters].sort());
    assert.match(n.sha256, /^[a-f0-9]{64}$/u);
    for (const c of changes) {
      assert.deepEqual(Object.keys(c).sort(), ["after", "before", "chapter", "highlights", "page"]);
      assert.notEqual(c.before, c.after);
    }
  }
});
