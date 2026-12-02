import { decodeCatalog, lookup, normalized, officialUrl } from "./lookup.js";
import { splitNhiItems, priorReviewSentences, highlightNhiSlice } from "./nhi-checklist.js";
import { validateRules } from "./nhi-data.js";
import { QUICK_CHAPTERS, sectionTitle, splitLabelText } from "./label-text.js";

const form = document.querySelector("#search-form");
const input = document.querySelector("#query");
const status = document.querySelector("#status");
const results = document.querySelector("#results");
const loadMoreButton = document.querySelector("#load-more");
const dataVersion = document.querySelector("#data-version");
const coverageSummary = document.querySelector("#coverage-summary");
const freshnessWarning = document.querySelector("#freshness-warning");
const notice = document.querySelector(".notice");
const searchPanel = document.querySelector("#search-panel");
const compactLayout = window.matchMedia("(max-width: 560px)");
const MAX_DATA_AGE_DAYS = 14;
let catalogPromise;
let generation = 0;
let matches = [];
let shown = 0;
let readerObserver;

function updateCompactLayout() {
  notice.open = !compactLayout.matches;
  searchPanel.open = !compactLayout.matches || !document.body.classList.contains("reading-label");
}
compactLayout.addEventListener("change", updateCompactLayout);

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

let nhiIndexPromise;
let nhiRulesPromise;
const NHI_PAGE = "https://www.nhi.gov.tw/ch/np-2508-1.html";

function renderNhiChapter(section, number, source, matchedChapter) {
  const header = element("header", undefined, "nhi-chapter-header");
  header.append(element("h3", `給付章節 ${number}`));
  if (matchedChapter) header.append(element("p", `品項列章節 ${number} 未有獨立條文，顯示父章節 ${matchedChapter} 原文。`, "nhi-matched-chapter"));
  const sentences = priorReviewSentences(source);
  if (sentences.length) {
    header.append(element("span", "需事前審查", "nhi-prior-review-tag"));
    for (const sentence of sentences) {
      header.append(element("blockquote", sentence.text, "nhi-prior-review-sentence"));
    }
  }
  section.append(header);
  const parts = splitNhiItems(source);
  const original = element("div", undefined, "nhi-original-text");
  if (parts.some(part => part.marker)) {
    section.append(element("h4", "條件核對清單"));
    original.setAttribute("role", "group");
    original.setAttribute("aria-label", `給付章節 ${number} 條件核對清單`);
  }
  let itemNumber = 0;
  for (const part of parts) {
    const text = element("span", undefined, "nhi-item-text");
    for (const slice of highlightNhiSlice(source, part.start, part.end, sentences)) {
      text.append(slice.highlight ? element("mark", slice.text, "nhi-prior-review") : document.createTextNode(slice.text));
    }
    if (part.marker) {
      const label = element("label", undefined, "nhi-checklist-item");
      const checkbox = element("input");
      checkbox.type = "checkbox";
      checkbox.autocomplete = "off";
      checkbox.checked = false;
      checkbox.setAttribute("aria-label", `核對給付章節 ${number} 第 ${++itemNumber} 項：${part.marker}`);
      label.append(checkbox, text);
      original.append(label);
    } else original.append(text);
  }
  section.append(original);
}

async function showNhi(item, panel, token) {
  panel.append(element("h2", "健保給付規定"));
  panel.append(element("p", `健保碼：${item.nhi_codes.join("、") || "未列健保碼"}`));
  panel.append(element("p", "顯示健保碼、章節與條文不代表符合健保給付，請依官方現行規定確認。", "nhi-disclaimer"));
  panel.append(element("p", "勾選僅供核對、不儲存、不代表符合給付", "nhi-checklist-note"));
  panel.append(externalLink("健保署官方給付規定", NHI_PAGE));
  const content = element("div");
  content.textContent = "健保規定讀取中…";
  panel.append(content);
  try {
    nhiIndexPromise ??= loadJson("./data/nhi/index.json", "健保對照資料讀取失敗，請至健保署確認。")
      .catch(error => { nhiIndexPromise = undefined; throw error; });
    const index = await nhiIndexPromise;
    if (token !== generation) return;
    if (index.schema_version !== 1 || !index.items || typeof index.available !== "boolean") {
      throw new Error("健保對照資料格式錯誤，請至健保署確認。");
    }
    content.replaceChildren();
    if (index.nhi_rules_status === "failed") {
      const message = index.available && index.meta
        ? `健保條文最近一次更新失敗，目前顯示 ${index.meta.version} 版本（${index.meta.version_date}）`
        : "健保條文尚未取得";
      const warning = element("div", undefined, "nhi-update-warning nhi-error");
      warning.setAttribute("role", "status");
      warning.append(element("p", message));
      warning.append(element("p", `最近檢查：${index.nhi_rules_last_checked_at || "未提供"}｜原因：${index.nhi_rules_last_error || "未提供"}`));
      content.append(warning);
    }
    const numbers = new Set();
    for (const code of item.nhi_codes) {
      const entries = index.items[code];
      if (!Array.isArray(entries) || !entries.length) throw new Error(`健保對照資料缺少 ${code}，請至健保署確認。`);
      const chapters = [...new Set(entries.flatMap(entry => entry.chapters))];
      if (!chapters.every(number => typeof number === "string")) throw new Error("健保章節資料格式錯誤。");
      content.append(element("p", `${code}：${chapters.length ? `給付章節 ${chapters.join("、")}` : "健保品項檔未列給付規定章節"}`));
      chapters.forEach(number => numbers.add(number));
    }
    if (!item.nhi_codes.length) content.append(element("p", "此藥證未連結健保碼；健保品項檔未列給付規定章節。"));
    if (!index.available) {
      if (index.nhi_rules_status !== "failed") content.append(element("p", "健保條文尚未取得", "nhi-error"));
      return;
    }
    if (!validCalendarDate(index.meta?.version_date)) throw new Error("健保規定版本日期錯誤，請至健保署確認。");
    content.append(element("p", `規定版本：${index.meta.version_date}｜來源擷取：${index.meta.retrieved_at}`, "nhi-version"));
    if (!numbers.size) return;
    const missing = [...numbers].filter(number => index.missing_chapters?.includes(number));
    if (missing.length) throw new Error(`保留的健保規定未含章節 ${missing.join("、")}，請至健保署確認。`);
    nhiRulesPromise ??= loadJson("./data/nhi/rules.json", "健保條文讀取失敗，請至健保署確認。")
      .then(validateRules).catch(error => { nhiRulesPromise = undefined; throw error; });
    const rules = await nhiRulesPromise;
    if (token !== generation) return;
    if (rules.meta.version_date !== index.meta.version_date || rules.meta.docx_sha256 !== index.meta.docx_sha256) {
      throw new Error("健保條文與對照資料版本不一致，請重新整理或至健保署確認。");
    }
    // Validate every requested chapter before showing any text.
    for (const number of numbers) {
      if (!rules.chapters[number]?.text?.trim()) throw new Error(`健保規定缺少章節 ${number}，請至健保署確認。`);
    }
    for (const number of numbers) {
      const section = element("section", undefined, "nhi-chapter");
      renderNhiChapter(section, number, rules.chapters[number].text, rules.chapters[number].matchedChapter);
      content.append(section);
    }
  } catch (error) {
    if (token !== generation) return;
    content.append(element("p", error instanceof Error ? error.message : "健保規定讀取失敗，請至健保署確認。", "nhi-error"));
  }
}

async function showLabel(item, token) {
  document.body.classList.add("reading-label");
  updateCompactLayout();
  const article = basicInfo(item, false);
  article.classList.add("label-view");
  const readerHeader = element("header", undefined, "label-reader-header");
  readerHeader.append(article.querySelector(".drug-name"));
  article.prepend(readerHeader);
  const back = internalLink("返回查詢", new URLSearchParams());
  const links = element("p", undefined, "resource-links");
  links.append(externalLink("食藥署仿單頁", officialUrl(item.license_no)));
  const nhiJump = element("a", "健保給付");
  nhiJump.href = "#nhi-rules";
  links.append(nhiJump);
  article.append(links);
  const panels = element("div", undefined, "drug-panels");
  const nhiPanel = element("section", undefined, "nhi-panel");
  nhiPanel.id = "nhi-rules";
  nhiPanel.setAttribute("aria-label", "健保給付規定");
  const labelPanel = element("section", undefined, "label-panel");
  labelPanel.setAttribute("aria-label", "仿單");
  labelPanel.append(element("h2", "仿單"));
  panels.append(nhiPanel, labelPanel);
  article.append(panels);
  results.append(back, article);
  const nhiReady = showNhi(item, nhiPanel, token);
  if (!item.document_path) {
    labelPanel.append(element("p", "尚無結構化仿單，請至食藥署確認；不保證該頁有仿單。"));
    await nhiReady;
    if (token !== generation) return;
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
  labelPanel.append(element("p", `仿單版本：${doc.version || "未提供"}｜仿單日期：${doc.approved_at || "未提供"}`, "label-version"));
  const chips = element("nav", undefined, "quick-chapters");
  chips.setAttribute("aria-label", "常用章節");
  readerHeader.append(chips);
  const toc = element("details", undefined, "label-toc");
  toc.id = "label-toc";
  toc.append(element("summary", "全部章節"));
  const nav = element("nav");
  nav.setAttribute("aria-label", "仿單章節目錄");
  const list = element("ol");
  nav.append(list);
  toc.append(nav);
  const controls = element("div", undefined, "chapter-controls");
  const expand = element("button", "全部展開");
  const collapse = element("button", "全部收合");
  expand.type = collapse.type = "button";
  controls.append(expand, collapse);
  labelPanel.append(controls, toc);
  const chapters = [];
  function jumpLink(text, blocks) {
    const a = element("a", text);
    a.href = `#${blocks[0].id}`;
    a.addEventListener("click", event => {
      if (event.button || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      blocks.forEach(block => { block.open = true; });
      const url = new URL(location.href);
      url.hash = blocks[0].id;
      if (url.href !== location.href) history.pushState(null, "", url);
      blocks[0].scrollIntoView({ block: "start" });
      blocks[0].querySelector("summary").focus({ preventScroll: true });
    });
    return a;
  }
  doc.sections.forEach((section, i) => {
    const id = `section-${i + 1}`;
    const title = sectionTitle(section, i);
    const block = element("details", undefined, "label-section");
    block.id = id;
    block.open = QUICK_CHAPTERS[1].matches.test(title);
    const summary = element("summary");
    summary.append(element("h3", title));
    const original = element("div", undefined, "original-text");
    for (const part of splitLabelText(section.content_text || "")) {
      const paragraph = element(part.heading ? "h4" : "p", undefined,
        part.heading ? "original-subheading" : part.marker ? "numbered-item" : "");
      if (part.marker && !part.heading) {
        paragraph.append(element("strong", part.marker), document.createTextNode(part.text.slice(part.marker.length)));
      } else paragraph.textContent = part.text;
      original.append(paragraph);
    }
    block.append(summary, original);
    const li = element("li");
    li.append(jumpLink(title, [block]));
    list.append(li);
    chapters.push({ block, title });
    labelPanel.append(block);
  });
  for (const chapter of QUICK_CHAPTERS) {
    const blocks = chapters.filter(({ title }) => chapter.matches.test(title)).map(({ block }) => block);
    if (blocks.length) chips.append(jumpLink(chapter.label, blocks));
  }
  chips.append(jumpLink("全部章節", [toc]));
  expand.addEventListener("click", () => chapters.forEach(({ block }) => { block.open = true; }));
  collapse.addEventListener("click", () => chapters.forEach(({ block }) => { block.open = false; }));
  // Match scroll clearance to the real wrapped header, including iframe widths/zoom.
  function measureHeader() {
    article.style.setProperty("--reader-header-height", `${readerHeader.getBoundingClientRect().height + 16}px`);
  }
  measureHeader();
  readerObserver = new ResizeObserver(measureHeader);
  readerObserver.observe(readerHeader);
  await nhiReady;
  if (token !== generation) return;
  status.textContent = `已開啟仿單：${item.license_no}`;
  if (/^#(?:section-\d+|label-toc)$/u.test(location.hash)) {
    const target = document.getElementById(location.hash.slice(1));
    if (target) { target.open = true; target.scrollIntoView(); }
  }
}

async function renderRoute() {
  const token = ++generation;
  readerObserver?.disconnect();
  const params = new URLSearchParams(location.search);
  document.body.classList.toggle("reading-label", params.has("license"));
  updateCompactLayout();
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
    const fullCoverage = element("span", [
      `逐步補齊中：已有結構化仿單 ${coverage.searchable_text_documents.toLocaleString("zh-TW")}／有效藥證 ${count}（${(coverage.document_count ? coverage.searchable_text_documents / coverage.document_count * 100 : 0).toFixed(2)}%）`,
      `最後更新：${date}`,
      `${coverage.metadata_only_documents.toLocaleString("zh-TW")} 份尚無結構化仿單（連食藥署仿單頁）`,
    ].join("｜"), "coverage-full");
    const compactCoverage = element("span", `仿單 ${coverage.searchable_text_documents.toLocaleString("zh-TW")}／${count}｜${date}`, "coverage-compact");
    compactCoverage.setAttribute("aria-hidden", "true");
    coverageSummary.replaceChildren(fullCoverage, compactCoverage);
  })
  .catch(() => {
    showFreshnessWarning("");
    dataVersion.textContent = "資料版本：無法讀取，請勿據此判斷資料已更新。";
    coverageSummary.textContent = "資料涵蓋：無法讀取，請勿假設資料完整。";
  });

renderRoute();
