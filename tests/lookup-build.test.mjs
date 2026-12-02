import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { mkdtemp, readFile, readdir, rm, stat, writeFile } from "node:fs/promises";
import os from "node:os";
import path from "node:path";
import test from "node:test";
import { decodeCatalog, officialUrl, lookup } from "../web/lookup.js";

const root = path.resolve(import.meta.dirname, "..");

test("builds a compact lookup index and emits only structured label text", async () => {
  const temporaryRoot = await mkdtemp(path.join(os.tmpdir(), "tfda-lookup-test-"));
  const output = path.join(temporaryRoot, "site");
  try {
    execFileSync(process.execPath, ["scripts/build-lookup.mjs", "--input",
      "tests/fixtures/lookup-sample.json", "--output", output], { cwd: root });
    const manifest = JSON.parse(await readFile(path.join(output, "data/manifest.json"), "utf8"));
    assert.equal(manifest.document_count, 4);
    assert.equal(manifest.section_count, 6);
    assert.equal(manifest.data_retrieved_at, "2026-09-15T00:00:00Z");
    assert.match(manifest.dataset_sha256, /^[a-f0-9]{64}$/u);
    const coverage = JSON.parse(await readFile(path.join(output, "data/coverage.json"), "utf8"));
    assert.deepEqual(coverage, { schema_version: 1, document_count: 4,
      searchable_text_documents: 3, metadata_only_documents: 1 });
    const serialized = await readFile(path.join(output, "data/catalog.json"), "utf8");
    const catalog = decodeCatalog(JSON.parse(serialized));
    assert.equal(catalog.length, 4);
    assert.equal((await readdir(path.join(output, "data/documents"))).length, 3);
    assert.equal(catalog.find(item => item.license_no === "測試藥證字第000004號").document_path, "");
    assert.ok(Buffer.byteLength(serialized) < 10_000_000);
    assert.equal(manifest.lookup_index_bytes, Buffer.byteLength(serialized));
    assert.doesNotMatch(serialized, /nhi_items|price|official_events|search_text|record_id|meta"/u);
    assert.deepEqual(catalog[0].nhi_codes, ["A000000001"]);
    assert.deepEqual(catalog[0].atc_codes, ["A01AA01"]);
    let bytes = 0;
    for (const item of catalog.filter(item => item.document_path)) {
      const raw = await readFile(path.join(output, item.document_path), "utf8");
      const doc = JSON.parse(raw);
      bytes += Buffer.byteLength(raw);
      assert.equal(doc.license_no, item.license_no);
      assert.equal(doc.official_url, officialUrl(item.license_no));
      assert.doesNotMatch(raw, /search_text|content_html|pdf_urls|data:image|<img\b|nhi_items/u);
    }
    assert.equal(bytes, manifest.structured_label_bytes);
    await assert.rejects(stat(path.join(output, "pagefind")), { code: "ENOENT" });
    assert.ok((await stat(path.join(output, ".tfda-label-search-generated"))).isFile());
  } finally {
    await rm(temporaryRoot, { recursive: true, force: true });
  }
});

test("ignores legacy file links and replaces untrusted official URLs with the license page", async () => {
  const temporaryRoot = await mkdtemp(path.join(os.tmpdir(), "tfda-lookup-url-test-"));
  const input = path.join(temporaryRoot, "input.json");
  const output = path.join(temporaryRoot, "site");
  try {
    const payload = JSON.parse(
      await readFile(path.join(root, "tests/fixtures/lookup-sample.json"), "utf8"),
    );
    for (const doc of payload.documents) {
      doc.pdf_urls = ["https://example.com/not-official.pdf"];
      doc.official_url = "https://mcp.fda.gov.tw/test/official-file.pdf";
    }
    // An empty API insert with titles/search terms alone has no searchable insert text.
    const empty = payload.documents[0];
    empty.source_kind = "tfda_structured_insert";
    empty.sections.forEach((section) => { section.content_text = " "; });
    payload.documents[1].source_kind = "no_document";
    await writeFile(input, JSON.stringify(payload), "utf8");
    execFileSync(process.execPath, [
      "scripts/build-lookup.mjs", "--input", input, "--output", output,
    ], { cwd: root, stdio: "pipe" });
    const coverage = JSON.parse(await readFile(path.join(output, "data/coverage.json"), "utf8"));
    assert.equal(coverage.searchable_text_documents, 1);
    assert.equal((await readdir(path.join(output, "data/documents"))).length, 1);
    assert.equal(coverage.metadata_only_documents, 3);
    for (const filename of await readdir(path.join(output, "data/documents"))) {
      const text = await readFile(path.join(output, "data/documents", filename), "utf8");
      const doc = JSON.parse(text);
      assert.equal(doc.official_url,
        `https://mcp.fda.gov.tw/im_detail_1/${encodeURIComponent(doc.license_no)}`);
      assert.doesNotMatch(text, /pdf_urls|official-file|example\.com/u);
      if (doc.license_no === empty.license_no) {
        assert.equal(doc.source_kind, "metadata_only");
        assert.equal(doc.sections.length, 1);
        assert.equal(doc.sections[0].id, "metadata-only");
      }
    }
    payload.documents[0].source_kind = "pdf_text";
    await writeFile(input, JSON.stringify(payload), "utf8");
    assert.throws(() => execFileSync(process.execPath, [
      "scripts/build-lookup.mjs", "--input", input, "--output", output,
    ], { cwd: root, stdio: "pipe" }), (error) => {
      assert.match(error.stderr.toString(), /非結構化仿單來源/u);
      return true;
    });
  } finally {
    await rm(temporaryRoot, { recursive: true, force: true });
  }
});

test("rejects an unknown event type or non-TFDA event source", async () => {
  const temporaryRoot = await mkdtemp(path.join(os.tmpdir(), "tfda-event-url-test-"));
  const input = path.join(temporaryRoot, "input.json");
  const output = path.join(temporaryRoot, "site");
  try {
    const payload = JSON.parse(
      await readFile(path.join(root, "tests/fixtures/lookup-sample.json"), "utf8"),
    );
    payload.documents[1].official_events[0].event_type = "unknown_event";
    await writeFile(input, JSON.stringify(payload), "utf8");
    assert.throws(
      () => execFileSync(process.execPath, [
        "scripts/build-lookup.mjs", "--input", input, "--output", output,
      ], { cwd: root, stdio: "pipe" }),
      (error) => {
        assert.match(error.stderr.toString(), /未知的 TFDA 事件類型/u);
        return true;
      },
    );

    payload.documents[1].official_events[0].event_type = "safety_alert";
    payload.documents[1].official_events[0].source_url = "https://example.com/not-tfda.json";
    await writeFile(input, JSON.stringify(payload), "utf8");
    assert.throws(
      () => execFileSync(process.execPath, [
        "scripts/build-lookup.mjs", "--input", input, "--output", `${output}-second`,
      ], { cwd: root, stdio: "pipe" }),
      (error) => {
        assert.match(error.stderr.toString(), /不是 TFDA 開放資料 HTTPS 網址/u);
        return true;
      },
    );
  } finally {
    await rm(temporaryRoot, { recursive: true, force: true });
  }
});

test("accepts a real-size shortage status but keeps a hard length limit", async () => {
  const temporaryRoot = await mkdtemp(path.join(os.tmpdir(), "tfda-event-length-test-"));
  const input = path.join(temporaryRoot, "input.json");
  const output = path.join(temporaryRoot, "site");
  try {
    const payload = JSON.parse(
      await readFile(path.join(root, "tests/fixtures/lookup-sample.json"), "utf8"),
    );
    payload.documents[1].official_events[0].status = "供".repeat(917);
    await writeFile(input, JSON.stringify(payload), "utf8");
    execFileSync(process.execPath, [
      "scripts/build-lookup.mjs", "--input", input, "--output", output,
    ], { cwd: root, stdio: "pipe" });

    payload.documents[1].official_events[0].status = "供".repeat(2001);
    await writeFile(input, JSON.stringify(payload), "utf8");
    assert.throws(
      () => execFileSync(process.execPath, [
        "scripts/build-lookup.mjs", "--input", input, "--output", `${output}-too-long`,
      ], { cwd: root, stdio: "pipe" }),
      (error) => {
        assert.match(error.stderr.toString(), /事件標題或狀態過長/u);
        return true;
      },
    );
  } finally {
    await rm(temporaryRoot, { recursive: true, force: true });
  }
});

test("rejects invalid dates or non-official links in NHI items", async () => {
  const temporaryRoot = await mkdtemp(path.join(os.tmpdir(), "tfda-nhi-url-test-"));
  const input = path.join(temporaryRoot, "input.json");
  const output = path.join(temporaryRoot, "site");
  try {
    const payload = JSON.parse(
      await readFile(path.join(root, "tests/fixtures/lookup-sample.json"), "utf8"),
    );
    payload.documents[0].nhi_items[0].effective_from = "2026-02-30";
    await writeFile(input, JSON.stringify(payload), "utf8");
    assert.throws(
      () => execFileSync(process.execPath, [
        "scripts/build-lookup.mjs", "--input", input, "--output", output,
      ], { cwd: root, stdio: "pipe" }),
      (error) => {
        assert.match(error.stderr.toString(), /健保有效日期格式錯誤/u);
        return true;
      },
    );

    payload.documents[0].nhi_items[0].effective_from = "2026-01-01";
    payload.documents[0].nhi_items[0].rule_url = "https://example.com/not-nhi";
    await writeFile(input, JSON.stringify(payload), "utf8");
    assert.throws(
      () => execFileSync(process.execPath, [
        "scripts/build-lookup.mjs", "--input", input, "--output", `${output}-second`,
      ], { cwd: root, stdio: "pipe" }),
      (error) => {
        assert.match(error.stderr.toString(), /不是指定的官方 HTTPS 網址/u);
        return true;
      },
    );
  } finally {
    await rm(temporaryRoot, { recursive: true, force: true });
  }
});

test("rejects oversized lookup data and duplicate licenses while preserving prior build", async () => {
  const temporary = await mkdtemp(path.join(os.tmpdir(), "tfda-lookup-limit-"));
  try {
    const output = path.join(temporary, "site");
    const input = path.join(temporary, "input.json");
    const run = () => execFileSync(process.execPath, ["scripts/build-lookup.mjs", "--input", input, "--output", output], { cwd: root, stdio: "pipe" });
    const payload = JSON.parse(await readFile("tests/fixtures/lookup-sample.json", "utf8"));
    await writeFile(input, JSON.stringify(payload));
    run();
    const before = await readFile(path.join(output, "data/catalog.json"), "utf8");
    payload.documents[0].drug_name_en = "A".repeat(10_000_000);
    await writeFile(input, JSON.stringify(payload));
    assert.throws(run, error => { assert.match(error.stderr.toString(), /超過 10 MB/u); return true; });
    assert.equal(await readFile(path.join(output, "data/catalog.json"), "utf8"), before);
    payload.documents[0].drug_name_en = "Alpha";
    payload.documents[1].license_no = payload.documents[0].license_no;
    await writeFile(input, JSON.stringify(payload));
    assert.throws(run, error => { assert.match(error.stderr.toString(), /重複藥證/u); return true; });
    assert.equal(await readFile(path.join(output, "data/catalog.json"), "utf8"), before);
  } finally { await rm(temporary, { recursive: true, force: true }); }
});

test("NHI mapping and rules stay outside catalog; missing chapter preserves prior site", async () => {
  const temporary = await mkdtemp(path.join(os.tmpdir(), "tfda-nhi-build-"));
  const output = path.join(temporary, "site");
  const input = path.join(temporary, "input.json");
  const run = () => execFileSync(process.execPath, ["scripts/build-lookup.mjs", "--input", input,
    "--nhi-rules", "tests/fixtures/nhi/rules.json", "--output", output], { cwd: root, stdio: "pipe" });
  try {
    const payload = JSON.parse(await readFile("tests/fixtures/lookup-sample.json", "utf8"));
    payload.documents[3].nhi_items = [{ code: "NO_CHAPTER", benefit_chapter: "" }];
    await writeFile(input, JSON.stringify(payload));
    run();
    const index = JSON.parse(await readFile(path.join(output, "data/nhi/index.json"), "utf8"));
    const rules = JSON.parse(await readFile(path.join(output, "data/nhi/rules.json"), "utf8"));
    assert.equal(index.meta.version_date, "2026-07-23");
    assert.deepEqual(index.items.A000000001[0].chapters, ["1.1"]);
    assert.equal(index.items.A000000001.length, 1);
    assert.deepEqual(index.items.NO_CHAPTER[0].chapters, []);
    assert.match(rules.chapters["1.1"].text, /限符合官方條文/u);
    const before = await readFile(path.join(output, "data/catalog.json"), "utf8");
    assert.doesNotMatch(before, /限符合官方|benefit_chapter|rule_url/u);
    payload.documents[0].nhi_items[0].benefit_chapter = "8.999";
    await writeFile(input, JSON.stringify(payload));
    assert.throws(run, error => { assert.match(error.stderr.toString(), /缺少章節：8.999/u); return true; });
    assert.equal(await readFile(path.join(output, "data/catalog.json"), "utf8"), before);
  } finally { await rm(temporary, { recursive: true, force: true }); }
});


test("prepared E2E NHI mapping does not add unrelated ATCs to another license", async () => {
  execFileSync(process.execPath, ["scripts/prepare-e2e.mjs"], { cwd: root, stdio: "pipe" });
  const catalog = decodeCatalog(JSON.parse(await readFile(path.join(root, "output/e2e/site/data/catalog.json"), "utf8")));
  const license = "測試藥證字第000001號";
  for (const q of [license, "甲測試錠", "ａｌｐｈａ ｔｅｓｔ", "a000000001", "ａ０１ａａ０１"]) {
    assert.deepEqual(lookup(catalog, q).map(item => item.license_no), [license], q);
  }
  const other = catalog.find(item => item.license_no === "測試藥證字第000004號");
  assert.deepEqual(other.nhi_codes, ["A000000004", "A000000005"]);
  assert.deepEqual(other.atc_codes, []);
});

test("failed NHI update publishes its status alongside labels, without an empty rule file", async () => {
  const temporary = await mkdtemp(path.join(os.tmpdir(), "tfda-nhi-status-build-"));
  try {
    for (const hasPrevious of [true, false]) {
      const output = path.join(temporary, hasPrevious ? "retained" : "unavailable");
      execFileSync(process.execPath, ["scripts/build-lookup.mjs", "--input", "tests/fixtures/lookup-sample.json",
        "--nhi-status", "tests/fixtures/nhi/failed-status.json",
        ...(hasPrevious ? ["--nhi-rules", "tests/fixtures/nhi/rules.json"] : []), "--output", output],
      { cwd: root, stdio: "pipe" });
      const index = JSON.parse(await readFile(path.join(output, "data/nhi/index.json"), "utf8"));
      const manifest = JSON.parse(await readFile(path.join(output, "data/manifest.json"), "utf8"));
      assert.equal(index.nhi_rules_status, "failed");
      assert.match(index.nhi_rules_last_error, /Word 下載失敗/u);
      assert.equal(manifest.nhi_rules_last_checked_at, index.nhi_rules_last_checked_at);
      assert.equal(index.available, hasPrevious);
      assert.equal((await readdir(path.join(output, "data/documents"))).length, 3);
      if (hasPrevious) {
        const rules = JSON.parse(await readFile(path.join(output, "data/nhi/rules.json"), "utf8"));
        assert.equal(rules.meta.version_date, "2026-07-23");
        assert.match(rules.chapters["1.1"].text, /限符合官方條文/u);
      } else {
        assert.equal(index.meta, null);
        await assert.rejects(stat(path.join(output, "data/nhi/rules.json")), { code: "ENOENT" });
      }
    }
  } finally { await rm(temporary, { recursive: true, force: true }); }
});

test("indication fits inline or moves to per-license text files under the unchanged 10MB gate", async () => {
  const temporary = await mkdtemp(path.join(os.tmpdir(), "tfda-indication-budget-"));
  try {
    const input = path.join(temporary, "input.json");
    const output = path.join(temporary, "site");
    const payload = JSON.parse(await readFile("tests/fixtures/lookup-sample.json", "utf8"));
    const run = () => execFileSync(process.execPath, ["scripts/build-lookup.mjs", "--input", input, "--output", output], { cwd: root, stdio: "pipe" });
    const source = "  適應症原文\r\n保留所有標點。  ";
    payload.documents[0].approved_indication = source;
    await writeFile(input, JSON.stringify(payload));
    run();
    let catalog = decodeCatalog(JSON.parse(await readFile(path.join(output, "data/catalog.json"), "utf8")));
    assert.equal(catalog[0].approved_indication, source);
    assert.equal(catalog[0].indication_path, "");
    const large = `${source}${"原文🙂".repeat(1_100_000)}`;
    payload.documents[0].approved_indication = large;
    await writeFile(input, JSON.stringify(payload));
    run();
    catalog = decodeCatalog(JSON.parse(await readFile(path.join(output, "data/catalog.json"), "utf8")));
    const item = catalog.find(row => row.license_no === payload.documents[0].license_no);
    assert.equal(item.approved_indication, "");
    assert.equal(item.indication_preview, Array.from(large).slice(0, 80).join(""));
    assert.match(item.indication_path, /^data\/indications\/[a-f0-9]{20}\.json$/u);
    const file = JSON.parse(await readFile(path.join(output, item.indication_path), "utf8"));
    assert.equal(file.approved_indication, large);
    assert.equal(file.license_no, item.license_no);
    assert.equal(file.source_field, "適應症");
    assert.ok((await stat(path.join(output, "data/catalog.json"))).size <= 10_000_000);
    const manifest = JSON.parse(await readFile(path.join(output, "data/manifest.json"), "utf8"));
    assert.equal(manifest.indication_file_count, 1);
    assert.equal(manifest.indication_file_bytes, (await stat(path.join(output, item.indication_path))).size);
    assert.equal(manifest.lookup_index_bytes, (await stat(path.join(output, "data/catalog.json"))).size);
  } finally { await rm(temporary, { recursive: true, force: true }); }
});
