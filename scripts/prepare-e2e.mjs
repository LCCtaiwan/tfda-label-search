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

execFileSync(process.execPath, [
  "scripts/build-lookup.mjs",
  "--input", "tests/fixtures/lookup-sample.json",
  "--input", capacityFile,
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
  data_retrieved_at: "2026-09-15T00:00:00+08:00",
  coverage: {
    active_licenses: publicCoverage.document_count,
    structured_licenses: publicCoverage.searchable_text_documents,
    metadata_only_licenses: publicCoverage.metadata_only_documents,
  },
}, null, 2)}\n`, "utf8");
