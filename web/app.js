import { decodeCatalog, lookup, normalized, officialUrl } from "./lookup.js";

const form = document.querySelector("#search-form");
const input = document.querySelector("#query");
const status = document.querySelector("#status");
const results = document.querySelector("#results");
const loadMoreButton = document.querySelector("#load-more");
const dataVersion = document.querySelector("#data-version");
const coverageSummary = document.querySelector("#coverage-summary");
const freshnessWarning = document.querySelector("#freshness-warning");
const MAX_DATA_AGE_DAYS = 14;
let catalogPromise;
let generation = 0;
let matches = [];
let shown = 0;

function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}

async function catalog() {
  if (!catalogPromise) {
    catalogPromise = loadJson("./data/catalog.json", "藥品查詢索引讀取失敗，請稍後重試。")
      .then(decodeCatalog).catch(error => { catalogPromise = null; throw error; });
  }
  return catalogPromise;
}

function navigate(url) {
  history.pushState(null, "", url);
  renderRoute();
}

function internalLink(text, params) {
  const url = new URL(location.href);
  url.search = params.toString();
  url.hash = "";
  const a = element("a", text);
  a.href = url.href;
  a.addEventListener("click", event => {
    if (event.button || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    navigate(url);
  });
  return a;
}

function externalLink(text, url) {
  const a = element("a", text);
  a.href = url;
  a.target = "_blank";
  a.rel = "noopener noreferrer";
  return a;
}

function basicInfo(item, linked) {
  const article = element("article");
  article.dataset.license = item.license_no;
  const heading = element("h2", undefined, "drug-name");
  const title = item.drug_name_zh || item.drug_name_en || item.license_no;
  heading.append(linked ? internalLink(title, new URLSearchParams({ license: item.license_no })) : document.createTextNode(title));
  article.append(heading, element("p", item.drug_name_en || "英文品名未提供", "english-name"));
  article.append(element("p", item.license_no, "license-number"));
  for (const [label, values] of [["成分", item.ingredients], ["健保碼", item.nhi_codes], ["ATC", item.atc_codes]]) {
    article.append(element("p", `${label}：${values.join("、") || "未提供"}`, "metadata"));
  }
  article.append(element("p", item.document_path ? "有結構化仿單" : "尚無結構化仿單（連食藥署）", "badge"));
  return article;
}

function showMore() {
  const end = Math.min(shown + 50, matches.length);
  for (const item of matches.slice(shown, end)) results.append(basicInfo(item, true));
  shown = end;
  status.textContent = `找到 ${matches.length} 張藥證，已顯示 ${shown} 張。`;
  loadMoreButton.hidden = shown >= matches.length;
}

async function showLabel(item, token) {
  const article = basicInfo(item, false);
  const back = internalLink("返回查詢", new URLSearchParams());
  const links = element("p", undefined, "resource-links");
  links.append(externalLink("食藥署仿單頁", officialUrl(item.license_no)));
  article.append(links);
  results.append(back, article);
  if (!item.document_path) {
    status.textContent = "尚無結構化仿單，請至食藥署確認；不保證該頁有仿單。";
    return;
  }
  status.textContent = "仿單讀取中…";
  const doc = await loadJson(`./${item.document_path}`, "仿單內容讀取失敗，請稍後重試或至食藥署確認。");
  if (token !== generation) return;
  if (doc.schema_version !== 1 || doc.license_no !== item.license_no || !Array.isArray(doc.sections)
    || !doc.sections.some(section => typeof section.content_text === "string" && section.content_text.trim())) {
    throw new Error("仿單內容與藥證不一致或沒有原文，請至食藥署確認。");
  }
  const nhi = new URL("https://lcctaiwan.github.io/chemodrugstable-query/nhi/");
  nhi.searchParams.set("q", item.nhi_codes[0] || item.drug_name_zh || item.drug_name_en);
  links.append(externalLink("健保給付", nhi.href));
  article.append(element("p", `仿單版本：${doc.version || "未提供"}｜仿單日期：${doc.approved_at || "未提供"}`, "label-version"));
  const nav = element("nav");
  nav.setAttribute("aria-label", "仿單章節目錄");
  nav.append(element("h3", "章節目錄"));
  const list = element("ol");
  nav.append(list);
  article.append(nav);
  doc.sections.forEach((section, i) => {
    const id = `section-${i + 1}`;
    const title = section.path?.length ? section.path.join(" › ") : [section.number, section.title].filter(Boolean).join(" ") || `章節 ${i + 1}`;
    const a = element("a", title);
    a.href = `#${id}`;
    const li = element("li");
    li.append(a);
    list.append(li);
    const block = element("section", undefined, "label-section");
    block.id = id;
    block.append(element("h3", title), element("p", section.content_text || "", "original-text"));
    article.append(block);
  });
  status.textContent = `已開啟仿單：${item.license_no}`;
  if (/^#section-\d+$/u.test(location.hash)) document.getElementById(location.hash.slice(1))?.scrollIntoView();
}

async function renderRoute() {
  const token = ++generation;
  const params = new URLSearchParams(location.search);
  input.value = params.get("q") ?? "";
  results.replaceChildren();
  loadMoreButton.hidden = true;
  matches = [];
  shown = 0;
  if (!params.has("license") && !input.value.trim()) {
    status.textContent = "請輸入至少 2 個字元的藥名、成分或代碼。";
    return;
  }
  status.textContent = "查詢中…";
  try {
    const documents = await catalog();
    if (token !== generation) return;
    if (params.has("license")) {
      const number = normalized(params.get("license"));
      const item = documents.find(doc => normalized(doc.license_no) === number);
      if (!item) throw new Error("查無此有效藥證，請核對許可證字號。");
      await showLabel(item, token);
      return;
    }
    matches = lookup(documents, input.value);
    if (matches.length === 1) await showLabel(matches[0], token);
    else if (matches.length) showMore();
    else status.textContent = "查無符合的藥證。此處只比對藥品基本資料，不查仿單內文。";
  } catch (error) {
    if (token !== generation) return;
    status.textContent = error instanceof Error ? error.message : "查詢失敗，請稍後重試。";
  }
}

form.addEventListener("submit", event => {
  event.preventDefault();
  const url = new URL(location.href);
  url.search = new URLSearchParams({ q: input.value.trim() }).toString();
  url.hash = "";
  navigate(url);
});
loadMoreButton.addEventListener("click", showMore);
window.addEventListener("popstate", renderRoute);
function validCalendarDate(value) {
  if (!/^\d{4}-\d{2}-\d{2}$/u.test(value)) return false;
  const parsed = new Date(`${value}T00:00:00Z`);
  return !Number.isNaN(parsed.valueOf()) && parsed.toISOString().slice(0, 10) === value;
}

function taipeiToday() {
  const parts = new Intl.DateTimeFormat("en", {
    timeZone: "Asia/Taipei",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).formatToParts(new Date());
  const values = Object.fromEntries(parts.map((part) => [part.type, part.value]));
  return `${values.year}-${values.month}-${values.day}`;
}

function showFreshnessWarning(value) {
  const dataDate = String(value ?? "").slice(0, 10);
  const today = taipeiToday();
  if (!validCalendarDate(dataDate) || !validCalendarDate(today)) {
    freshnessWarning.textContent = "注意：無法確認官方資料更新日期。請先到官方來源核對，再用於工作。";
    freshnessWarning.hidden = false;
    return "日期未提供";
  }
  const dayMilliseconds = 24 * 60 * 60 * 1000;
  const ageDays = Math.round(
    (Date.parse(`${today}T00:00:00Z`) - Date.parse(`${dataDate}T00:00:00Z`)) / dayMilliseconds,
  );
  if (ageDays < -1) {
    freshnessWarning.textContent = "注意：官方資料日期晚於今天，日期可能有誤。請先到官方來源核對。";
    freshnessWarning.hidden = false;
  } else if (ageDays > MAX_DATA_AGE_DAYS) {
    freshnessWarning.textContent = `注意：這個網站的官方資料已 ${ageDays} 天沒有更新。請先到官方來源核對，再用於工作。`;
    freshnessWarning.hidden = false;
  } else {
    freshnessWarning.textContent = "";
    freshnessWarning.hidden = true;
  }
  return dataDate;
}
async function loadJson(path, message) {
  const response = await fetch(path, { cache: "no-cache" });
  if (!response.ok) throw new Error(message);
  return response.json();
}

Promise.all([
  loadJson("./data/manifest.json", "版本資料讀取失敗"),
  loadJson("./data/coverage.json", "涵蓋資料讀取失敗"),
])
  .then(([manifest, coverage]) => {
    const coverageCounts = [
      coverage.searchable_text_documents,
      coverage.metadata_only_documents,
    ];
    if (
      manifest.schema_version !== 1
      || coverage.schema_version !== 1
      || !Number.isInteger(manifest.document_count)
      || coverage.document_count !== manifest.document_count
      || coverageCounts.some((value) => !Number.isInteger(value) || value < 0)
      || coverage.searchable_text_documents + coverage.metadata_only_documents
        !== coverage.document_count
    ) {
      throw new Error("版本與涵蓋資料不一致");
    }
    const date = showFreshnessWarning(manifest.data_retrieved_at);
    const count = manifest.document_count.toLocaleString("zh-TW");
    const fingerprint = /^[a-f0-9]{64}$/u.test(manifest.dataset_sha256 ?? "")
      ? manifest.dataset_sha256.slice(0, 12)
      : "未提供";
    dataVersion.textContent = `資料版本：${date}｜${count} 份｜指紋 ${fingerprint}`;
    coverageSummary.textContent = [
      `逐步補齊中：已有結構化仿單 ${coverage.searchable_text_documents.toLocaleString("zh-TW")}／有效藥證 ${count}（${(coverage.document_count ? coverage.searchable_text_documents / coverage.document_count * 100 : 0).toFixed(2)}%）`,
      `最後更新：${date}`,
      `${coverage.metadata_only_documents.toLocaleString("zh-TW")} 份尚無結構化仿單（連食藥署仿單頁）`,
    ].join("｜");
  })
  .catch(() => {
    showFreshnessWarning("");
    dataVersion.textContent = "資料版本：無法讀取，請勿據此判斷資料已更新。";
    coverageSummary.textContent = "資料涵蓋：無法讀取，請勿假設資料完整。";
  });

renderRoute();
