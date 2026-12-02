import { execFileSync } from "node:child_process";
import { mkdir, readFile, writeFile } from "node:fs/promises";
import path from "node:path";
import process from "node:process";

const root = path.resolve(import.meta.dirname, "..");
const outputRoot = path.join(root, "output", "e2e");
const capacityFile = path.join(outputRoot, "capacity.json");
const site = path.join(outputRoot, "site");

execFileSync(process.execPath, [
  "scripts/generate-capacity-fixture.mjs",
  "--source", "tests/fixtures/structured-real-sample.json",
  "--output", capacityFile,
  "--documents", "110",
], { cwd: root, stdio: "inherit" });

const capacity = JSON.parse(await readFile(capacityFile, "utf8"));
capacity.retrieved_at = "2026-09-15T00:00:00Z";
await writeFile(capacityFile, `${JSON.stringify(capacity)}\n`, "utf8");

const lookupFile = path.join(outputRoot, "lookup.json");
const lookupFixture = JSON.parse(await readFile(path.join(root, "tests/fixtures/lookup-sample.json"), "utf8"));
lookupFixture.documents[0].nhi_items.push({ code: "A000000002", benefit_chapter: "1.1" });
lookupFixture.documents[1].nhi_items = [{ code: "A000000006", benefit_chapter: "1.1" }];
lookupFixture.documents[3].nhi_items = [{ code: "A000000004", benefit_chapter: "1.1" },
  { code: "A000000005", benefit_chapter: "" }];
await writeFile(lookupFile, JSON.stringify(lookupFixture));

execFileSync(process.execPath, [
  "scripts/build-lookup.mjs",
  "--input", lookupFile,
  "--input", capacityFile,
  "--nhi-rules", "tests/fixtures/nhi/rules.json",
  "--output", site,
], { cwd: root, stdio: "inherit" });

await mkdir(path.join(site, "data"), { recursive: true });
const publicCoverage = JSON.parse(
  await readFile(path.join(site, "data", "coverage.json"), "utf8"),
);
await writeFile(path.join(site, "data", "release.json"), `${JSON.stringify({
  schema_version: 1,
  release_id: "e2e-fixture",
  created_at: new Date().toISOString(),
  app_revision: "a".repeat(40),
  data_revision: "b".repeat(40),
  official_snapshot_id: "e2e-snapshot",
  nhi_rules_version_date: "2026-07-23",
  data_retrieved_at: "2026-09-15T00:00:00+08:00",
  coverage: {
    active_licenses: publicCoverage.document_count,
    structured_licenses: publicCoverage.searchable_text_documents,
    metadata_only_licenses: publicCoverage.metadata_only_documents,
  },
}, null, 2)}\n`, "utf8");
