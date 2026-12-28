import { decodeCatalog, lookup, normalized, officialUrl, suggestions, labelReference } from "./lookup.js";
import { validateRules } from "./nhi-data.js";
import { QUICK_CHAPTERS, sectionTitle, splitLabelText } from "./label-text.js";
import { ruleBlocks } from "./rule-text.js";
import { renderRevisions, taipeiTime } from "./revisions.js";
import { tfdaFallback } from "./tfda-links.js";

const form = document.querySelector("#search-form");
const input = document.querySelector("#query");
const status = document.querySelector("#status");
const results = document.querySelector("#results");
const freshnessWarning = document.querySelector("#freshness-warning");
const coverageSummary = document.querySelector("#coverage-summary");
const dataVersion = document.querySelector("#data-version");
const nhiNotice = document.querySelector("#nhi-update-notice");
const NHI_PAGE = "https://www.nhi.gov.tw/ch/np-2508-1.html";
const NHI_ITEMS = "https://info.nhi.gov.tw/INAE3000/INAE3000S01?type=app";
let catalogPromise;
let indexPromise;
let rulesPromise;
let generation = 0;
let routeSearch = queryKey();
let resultTabs;
let indicationSequence = 0;

function queryKey() {
  const params = new URLSearchParams(location.search);
  params.delete("tab");
  return params.toString();
}
function selectedTab() {
  const tab = new URLSearchParams(location.search).get("tab");
  return ["label", "changes"].includes(tab) ? tab : "nhi";
}

function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}

async function loadJson(path, message) {
  const response = await fetch(path, { cache: "no-cache" });
  if (!response.ok) throw new Error(message);
  try { return await response.json(); }
  catch { throw new Error(message); }
}

function catalog() {
  catalogPromise ??= loadJson("./data/catalog.json", "藥品查詢索引讀取失敗，請稍後重試。")
    .then(decodeCatalog).catch(error => { catalogPromise = undefined; throw error; });
  return catalogPromise;
}

function nhiIndex() {
  indexPromise ??= loadJson("./data/nhi/index.json", "健保對照資料讀取失敗，請至健保署確認。")
    .then(index => {
      if (index.schema_version !== 1 || !index.items || typeof index.available !== "boolean") {
        throw new Error("健保對照資料格式錯誤，請至健保署確認。");
      }
      return index;
    }).catch(error => { indexPromise = undefined; throw error; });
  return indexPromise;
}

function nhiRules() {
  rulesPromise ??= loadJson("./data/nhi/rules.json", "健保條文讀取失敗，請至健保署確認。")
    .then(validateRules).catch(error => { rulesPromise = undefined; throw error; });
  return rulesPromise;
}

function externalLink(text, href, className) {
  const a = element("a", text, className);
  a.href = href;
  a.target = "_blank";
  a.rel = "noopener noreferrer";
  return a;
}

function navigate(url) {
  if (url.href !== location.href) history.pushState(null, "", url);
  renderRoute();
}

function licenseLink(text, number) {
  const a = element("a", text);
  a.dataset.licenseLink = number;
  a.href = `?${new URLSearchParams({ license: number, tab: selectedTab() })}`;
  a.addEventListener("click", event => {
    if (event.button || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    navigate(new URL(a.href));
  });
  return a;
}

function showNhiNotice(index, error) {
  nhiNotice.replaceChildren();
  if (error) nhiNotice.append(element("p", error));
  else if (index.nhi_rules_status === "failed") {
    const message = index.available && index.meta
      ? `健保條文最近一次更新失敗，目前顯示 ${index.meta.version} 版本（${index.meta.version_date}）`
      : "健保條文尚未取得";
    nhiNotice.append(element("p", message));
    nhiNotice.append(element("p", `最近檢查：${index.nhi_rules_last_checked_at || "未提供"}｜原因：${index.nhi_rules_last_error || "未提供"}`));
  } else if (!index.available) nhiNotice.append(element("p", "健保條文尚未取得"));
  nhiNotice.hidden = !nhiNotice.childElementCount;
}

function updateNhiMeta(index) {
  document.querySelector("#nhi-version-stat").textContent = `健保規定版本 ${index.meta?.version_date ? index.meta.version_date + "（民國 " + index.meta.version + "）" : "尚未取得"}`;
  document.querySelector("#chapter-count").textContent = `已解析 ${index.meta?.chapter_count ?? 0} 章`;
  showNhiNotice(index);
}

// Each code appears once per chapter, with all matched licenses retained.
function groupItems(matches, index) {
  const groups = new Map();
  const codes = new Set();
  const problems = new Set();
  for (const item of matches) for (const code of item.nhi_codes) {
    codes.add(code);
    const entries = index.items[code];
    if (!Array.isArray(entries) || !entries.length) { problems.add(code); continue; }
    for (const entry of entries) {
      if (!Array.isArray(entry.chapters) || entry.chapters.some(number => typeof number !== "string")) {
        problems.add(code); continue;
      }
      for (const chapter of entry.chapters.length ? entry.chapters : [""]) {
        if (!groups.has(chapter)) groups.set(chapter, new Map());
        const items = groups.get(chapter);
        if (!items.has(code)) items.set(code, { code, licenses: new Map(), urls: new Set() });
        const linked = items.get(code);
        if (item.license_no) linked.licenses.set(item.license_no, item);
        if (entry.name) linked.name = entry.name;
        if (typeof entry.rule_url === "string") linked.urls.add(entry.rule_url);
      }
    }
  }
  return { groups, codes, problems };
}

function chapterUrl(items, chapter) {
  const urls = [];
  for (const item of items.values()) for (const raw of item.urls) {
    for (const value of raw.split(/,(?=https:\/\/)/u)) {
      try {
        const url = new URL(value.trim());
        if (url.protocol === "https:" && ["info.nhi.gov.tw", "www.nhi.gov.tw"].includes(url.hostname)
          && !url.username && !url.password && ["", "443"].includes(url.port)) urls.push(url);
      } catch { /* Invalid source links are omitted, never used as navigation targets. */ }
    }
  }
  return (urls.find(url => {
    const name = url.searchParams.get("DurgFileName") || "";
    return name.startsWith(`${chapter}.`) || name.startsWith(`${chapter}_`);
  }) || urls[0])?.href;
}

function renderGroup(chapter, items, rule, error) {
  const card = element("article", undefined, "group");
  card.dataset.chapter = chapter;
  const head = element("div", undefined, "group-head");
  head.append(element("span", chapter || "未列", "chapter"));
  const heading = element("div");
  const title = rule?.title?.replace(/^\s*\d+(?:\.\d+)+[ \t]*\.?[ \t]*/u, "")
    || (chapter ? "給付規定原文章節" : "健保品項檔未列給付規定章節");
  heading.append(element("h2", title), element("p", `${items.size} 個符合品項`));
  if (rule?.matchedChapter) heading.append(element("p", `原文以父章節 ${rule.matchedChapter} 對應`, "nhi-matched-chapter"));
  head.append(heading);
  const body = element("div", undefined, "rule");
  const detail = element("details", undefined, "rule-details");
  detail.open = true;
  detail.append(element("summary", chapter ? `健保給付條文（${chapter}）` : "健保給付條文"));
  const content = element("div", undefined, "rule-details-body");
  if (rule && !error) {
    content.append(element("p", "依條款層級重新排版；文字內容保留健保署原文。", "rule-note"));
    const text = element("div", undefined, "rule-text");
    text.tabIndex = 0;
    text.setAttribute("role", "region");
    text.setAttribute("aria-label", `健保給付原文 ${chapter}`);
    for (const block of ruleBlocks(rule.text)) text.append(element("div", block.text, `rule-line ${block.kind}`));
    content.append(text);
  } else content.append(element("p", error || (chapter ? "健保條文尚未取得" : "健保品項檔未列給付規定章節；未列章節不等於沒有其他通則或申報限制。"), "rule-missing"));
  const links = element("div", undefined, "links");
  const url = chapterUrl(items, chapter);
  if (url) links.append(externalLink("開啟健保署章節 PDF", url));
  else links.append(externalLink("健保署給付規定", NHI_PAGE));
  links.append(externalLink("健保署即時品項查詢", NHI_ITEMS));
  content.append(links);
  detail.append(content);
  body.append(detail);
  const itemArea = element("div", undefined, "items");
  const itemDetails = element("details");
  itemDetails.append(element("summary", `查看對應健保品項（${items.size}）`));
  let populated = false;
  itemDetails.addEventListener("toggle", () => {
    if (!itemDetails.open || populated) return;
    populated = true;
    const list = element("div", undefined, "item-list");
    for (const item of items.values()) {
      const row = element("div", undefined, "item-row");
      row.append(element("b", item.code, "code"));
      const licenses = element("div", undefined, "item-licenses");
      if (!item.licenses.size && item.name) licenses.append(element("span", item.name));
      for (const license of item.licenses.values()) licenses.append(licenseLink(`${license.drug_name_zh || license.drug_name_en}｜${license.license_no}`, license.license_no));
      row.append(licenses);
      list.append(row);
    }
    itemDetails.append(list);
  });
  itemArea.append(itemDetails);
  card.append(head, body, itemArea);
  return card;
}

function createResultTabs(nhi, labels, licenseCount) {
  const tablist = element("div", undefined, "result-tabs");
  tablist.setAttribute("role", "tablist");
  tablist.setAttribute("aria-label", "查詢結果類型");
  tablist.setAttribute("aria-orientation", "horizontal");
  const changes = element("section", undefined, "revision-results");
  const panels = { nhi, label: labels, changes };
  const order = Object.keys(panels);
  let scope;
  let ready = false;
  function loadChanges() {
    if (ready && !changes.hidden && !changes.childElementCount) renderRevisions(changes, scope);
  }
  function setScope(grouped) {
    scope = licenseCount === undefined ? null : {
      chapters: grouped ? [...grouped.groups.keys()].filter(Boolean) : [],
      incomplete: !grouped || grouped.problems.size > 0 || grouped.groups.has(""),
    };
    ready = true;
    loadChanges();
  }
  const buttons = {};
  for (const name of order) {
    const tab = element("button");
    tab.type = "button";
    tab.id = `tab-${name}`;
    tab.setAttribute("role", "tab");
    tab.setAttribute("aria-controls", `panel-${name}`);
    panels[name].id = `panel-${name}`;
    panels[name].setAttribute("role", "tabpanel");
    panels[name].setAttribute("aria-labelledby", tab.id);
    panels[name].tabIndex = 0;
    tab.addEventListener("click", () => activate(name, true));
    tab.addEventListener("keydown", event => {
      let next;
      if (event.key === "ArrowRight") next = order[(order.indexOf(name) + 1) % order.length];
      else if (event.key === "ArrowLeft") next = order[(order.indexOf(name) + order.length - 1) % order.length];
      else if (event.key === "Home") next = "nhi";
      else if (event.key === "End") next = order.at(-1);
      if (!next) return;
      event.preventDefault();
      activate(next, true);
      buttons[next].focus({ preventScroll: true });
    });
    buttons[name] = tab;
    tablist.append(tab);
  }
  function activate(name, writeUrl) {
    for (const key of order) {
      const active = key === name;
      buttons[key].setAttribute("aria-selected", String(active));
      buttons[key].tabIndex = active ? 0 : -1;
      panels[key].hidden = !active;
    }
    loadChanges();
    if (writeUrl) {
      const url = new URL(location.href);
      url.searchParams.set("tab", name);
      url.hash = "";
      if (url.href !== location.href) history.pushState(null, "", url);
    }
    // Native open-in-new-tab also keeps the selected panel for license links.
    for (const link of results.querySelectorAll("a[data-license-link]")) {
      link.href = `?${new URLSearchParams({ license: link.dataset.licenseLink, tab: name })}`;
    }
  }
  function counts(chapters) {
    buttons.nhi.textContent = `健保給付（${chapters}章）`;
    buttons.label.textContent = `仿單（${licenseCount}張）`;
  }
  counts(0);
  if (licenseCount === undefined) {
    buttons.nhi.textContent = "健保給付";
    buttons.label.textContent = "仿單";
  }
  buttons.changes.textContent = "健保給付異動";
  results.append(tablist, nhi, labels, changes);
  activate(selectedTab(), false);
  return { activate, counts, setScope };
}

function revealHash() {
  const target = document.getElementById(location.hash.slice(1));
  if (!target || !/^doc-[a-f0-9]{20}-(?:toc|section-\d+)$/u.test(target.id)) return;
  resultTabs?.activate("label", false);
  if (selectedTab() !== "label") {
    const url = new URL(location.href);
    url.searchParams.set("tab", "label");
    history.replaceState(null, "", url);
  }
  for (let node = target; node; node = node.parentElement) {
    if (node.tagName === "DETAILS") node.open = true;
  }
  target.scrollIntoView({ block: "start" });
}

function jumpLink(text, target) {
  const a = element("a", text);
  a.href = `#${target.id}`;
  a.addEventListener("click", event => {
    if (event.button || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    target.open = true;
    const url = new URL(location.href);
    url.hash = target.id;
    if (url.href !== location.href) history.pushState(null, "", url);
    target.scrollIntoView({ block: "start" });
    target.querySelector("summary").focus({ preventScroll: true });
  });
  return a;
}

function appendParagraphs(container, source) {
  for (const part of splitLabelText(source)) {
    if (!part.text.trim()) {
      container.append(document.createTextNode(part.text));
      continue;
    }
    const major = part.marker.endsWith("、");
    const heading = part.heading || (major && part.text.trim().length <= 65 && !/[。；：]/u.test(part.text));
    const style = heading ? "original-subheading" : major ? "major-item"
      : /^[（(]/u.test(part.marker) ? "numbered-item sub-item" : part.marker ? "numbered-item" : "";
    const paragraph = element(heading ? "h4" : "p", undefined, style);
    if (part.marker && !heading) {
      const lead = major ? part.text.match(/^[^：。\n]{1,60}：/u)?.[0] || part.marker : part.marker;
      paragraph.append(element("strong", lead), document.createTextNode(part.text.slice(lead.length)));
    } else paragraph.textContent = part.text;
    container.append(paragraph);
  }
}

// Layout carries positions only. Never parse or insert source HTML in the browser.
function appendLayout(container, text, layout, title) {
  if (!Array.isArray(layout) || layout[0]?.[0] !== 0) return false;
  const fragment = document.createDocumentFragment();
  const stack = [fragment];
  for (let i = 0; i < layout.length; i++) {
    if (!Array.isArray(layout[i])) return false;
    const [start, kind, arg, cols] = layout[i];
    const end = i + 1 < layout.length ? layout[i + 1]?.[0] : text.length;
    if (!Number.isInteger(end) || end < start || end > text.length) return false;
    const parent = stack.at(-1);
    if (kind === "p" || kind === "h") {
      const value = text.slice(start, end);
      if (kind === "h") parent.append(element(parent === fragment ? "h4" : "strong", value, "original-subheading"));
      else if (parent !== fragment) parent.append(element("p", value));
      else appendParagraphs(parent, value);
      continue;
    }
    if (start !== end) return false;
    if (kind === "end") {
      if (stack.length === 1) return false;
      stack.pop();
      continue;
    }
    if (!["table", "tr", "td", "th", "ul", "ol", "li"].includes(kind)) return false;
    const node = element(kind);
    if (kind === "table") {
      // A nested table belongs to the same scroll region as its outer table.
      if (parent.closest?.(".label-table")) {
        parent.append(node);
        stack.push(node);
        continue;
      }
      const region = element("div", undefined, "label-table");
      region.tabIndex = 0;
      region.setAttribute("role", "region");
      region.setAttribute("aria-label", title + "表格，可左右捲動");
      region.append(node);
      parent.append(region);
    } else {
      if ((kind === "td" || kind === "th") && arg !== undefined) {
        if (![arg, cols].every(n => Number.isInteger(n) && n > 0 && n < 1000)) return false;
        node.rowSpan = arg;
        node.colSpan = cols;
      }
      if (kind === "ol" && Number.isInteger(arg)) node.start = arg;
      if (kind === "li" && Number.isInteger(arg)) node.value = arg;
      // Some TFDA cells contain a bare li. Keep the bullet inside its own cell.
      if (kind === "li" && parent.tagName === "TD") {
        const list = element("ul");
        list.append(node);
        parent.append(list);
      } else parent.append(node);
    }
    stack.push(node);
  }
  if (stack.length !== 1 || fragment.textContent !== text) return false;
  container.append(fragment);
  return true;
}

function appendLabel(container, doc, prefix) {
  container.append(element("p", `仿單版本：${doc.version || "未提供"}｜仿單日期：${doc.approved_at || "未提供"}`, "label-version"));
  const toc = element("details", undefined, "label-toc");
  toc.id = `${prefix}-toc`;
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
  const quick = element("nav", undefined, "quick-chapters");
  quick.setAttribute("aria-label", "常用章節");
  container.append(quick, controls, toc);
  const chapters = [];
  // 子節（path 有兩層以上）收進同一個上層章節，避免「用法及用量」「用法及用量 › 用法用量」重複出現。
  let parent = null;
  doc.sections.forEach((section, i) => {
    const path = section.path?.length ? section.path : null;
    const nested = path && path.length > 1 && parent?.top === path[0];
    const text = section.content_text || "";
    if (!text.trim() && !(path && path.length === 1)) return; // 官方只列標題、沒有內文的子節不顯示
    const title = nested ? path.slice(1).join(" › ") : sectionTitle(section, i);
    const block = element("details", undefined, nested ? "label-section label-subsection" : "label-section");
    block.id = `${prefix}-section-${i + 1}`;
    const summary = element("summary");
    summary.append(element(nested ? "h4" : "h3", title));
    const original = element("div", undefined, "original-text");
    block.append(summary);
    if (!appendLayout(original, text, section.layout, title)) {
      if (section.table_unformatted || section.layout) {
        block.append(element("p", "本節部分格式無法還原，請開啟官方仿單核對原始排版與表格欄位。", "layout-warning"));
      }
      appendParagraphs(original, text);
    }
    block.append(original);
    const li = element("li");
    li.append(jumpLink(title, block));
    if (nested) {
      parent.body.append(block);
      if (!parent.list) {
        parent.list = element("ol");
        parent.li.append(parent.list);
      }
      parent.list.append(li);
      block.open = parent.block.open && !parent.hasOpenChild;
      parent.hasOpenChild ||= block.open;
    } else {
      block.open = QUICK_CHAPTERS[1].matches.test(title);
      list.append(li);
      container.append(block);
      parent = path ? { top: path[0], block, body: original, li, list: null, hasOpenChild: false } : null;
      if (path && path.length > 1) parent = null;
    }
    chapters.push({ title: nested ? `${path[0]} › ${title}` : title, block });
  });
  for (const chapter of QUICK_CHAPTERS) {
    const target = chapters.find(({ title }) => chapter.matches.test(title));
    if (target) quick.append(jumpLink(chapter.label, target.block));
  }
  quick.append(jumpLink("全部章節", toc));
  expand.addEventListener("click", () => chapters.forEach(({ block }) => { block.open = true; }));
  collapse.addEventListener("click", () => chapters.forEach(({ block }) => { block.open = false; }));
}

function indicationCard(item, token) {
  const section = element("section", undefined, "approved-indication");
  section.append(element("h3", "TFDA 核准適應症"));
  const source = item.approved_indication || item.indication_preview || "";
  const text = element("div", (source.trim() || item.indication_path) ? source : "來源未提供", "indication-text indication-collapsed");
  text.id = `indication-${token}-${++indicationSequence}`;
  section.append(text);
  if (!source.trim() && !item.indication_path) return section;
  const toggle = element("button", "…展開", "indication-toggle");
  toggle.type = "button";
  toggle.setAttribute("aria-expanded", "false");
  toggle.setAttribute("aria-controls", text.id);
  const notice = element("p", "", "indication-status");
  notice.setAttribute("role", "status");
  let loaded = !item.indication_path;
  let pending = false;
  toggle.addEventListener("click", async () => {
    if (pending) return;
    const expanded = toggle.getAttribute("aria-expanded") === "true";
    if (!expanded && !loaded) {
      pending = true;
      notice.textContent = "適應症讀取中…";
      try {
        const payload = await loadJson(`./${item.indication_path}`, "適應症讀取失敗，請重試或至食藥署確認。");
        if (token !== generation) return;
        if (payload.schema_version !== 1 || payload.license_no !== item.license_no
          || payload.source_field !== "適應症" || typeof payload.approved_indication !== "string"
          || !payload.approved_indication.startsWith(item.indication_preview || "")) {
          throw new Error("適應症資料與藥證或預覽不一致，請至食藥署確認。");
        }
        text.textContent = payload.approved_indication;
        loaded = true;
        notice.textContent = "";
      } catch (error) {
        if (token !== generation) return;
        notice.textContent = error instanceof Error ? error.message : "適應症讀取失敗。";
        return;
      } finally { pending = false; }
    }
    const original = text.textContent;
    text.replaceChildren();
    if (expanded) text.textContent = original;
    else appendParagraphs(text, original);
    text.classList.toggle("indication-collapsed", expanded);
    toggle.setAttribute("aria-expanded", String(!expanded));
    toggle.textContent = expanded ? "…展開" : "收合";
  });
  section.append(toggle, notice);
  return section;
}

function labelCard(item, token, reference) {
  const card = element("article", undefined, "label-row");
  card.dataset.license = item.license_no;
  const info = element("div", undefined, "label-name");
  info.append(licenseLink(item.drug_name_zh || item.drug_name_en || "藥名未提供", item.license_no));
  info.append(element("span", item.drug_name_en || "英文品名未提供", "english-name"));
  info.append(element("div", item.license_no, "label-meta license-number"));
  const codes = reference ? ["查詢代碼", [reference.code]] : ["健保碼", item.nhi_codes];
  for (const [name, values] of [["成分", item.ingredients], codes, ["ATC", item.atc_codes]]) {
    info.append(element("div", `${name}：${values.join("、") || "未提供"}`, "label-meta"));
  }
  if (reference) info.append(externalLink("食藥署代碼對照依據（PDF）", reference.source, "label-meta"));
  const fallback = tfdaFallback(item);
  const official = officialUrl(item.license_no);
  const badge = item.document_path ? "有結構化仿單" : "尚無結構化仿單（連食藥署）";
  info.append(element("p", fallback?.note ?? badge, "badge"));
  const link = externalLink(fallback?.label ?? "官方仿單入口", fallback?.href ?? official, "insert-link");
  if (fallback?.href) {
    const actions = element("div", undefined, "tfda-links");
    actions.append(link, externalLink("TFDA 仿單清單", official));
    card.append(info, actions);
  } else {
    card.append(info, link);
  }
  card.append(indicationCard(item, token));
  if (item.document_path) {
    const detail = element("details", undefined, "label-full");
    detail.append(element("summary", "仿單全文"));
    const content = element("div", undefined, "label-content");
    const loadStatus = element("p", "展開後載入結構化仿單原文。", "label-status");
    content.append(loadStatus);
    detail.append(content);
    card.append(detail);
    const prefix = `doc-${item.document_path.match(/[a-f0-9]{20}/u)[0]}`;
    let phase = "idle";
    detail.addEventListener("toggle", async () => {
      if (!detail.open || phase !== "idle") return;
      phase = "loading";
      loadStatus.textContent = "仿單讀取中…";
      loadStatus.classList.remove("label-error");
      try {
        const doc = await loadJson(`./${item.document_path}`, "仿單內容讀取失敗，請收合後重新展開，或至食藥署確認。");
        if (token !== generation) return;
        if (doc.schema_version !== 1 || doc.license_no !== item.license_no || !Array.isArray(doc.sections)
          || !doc.sections.some(section => typeof section.content_text === "string" && section.content_text.trim())) {
          throw new Error("仿單內容與藥證不一致或沒有原文，請至食藥署確認。");
        }
        appendLabel(content, doc, prefix);
        loadStatus.textContent = `已載入仿單：${item.license_no}`;
        phase = "ready";
        revealHash();
      } catch (error) {
        if (token !== generation) return;
        phase = "idle";
        loadStatus.textContent = error instanceof Error ? error.message : "仿單讀取失敗。";
        loadStatus.classList.add("label-error");
      }
    });
    // A section deep link explicitly expands its own insert; ordinary q/license
    // navigation keeps every insert closed and makes no document request.
    if (location.hash.startsWith(`#${prefix}-`)) detail.open = true;
  }
  return card;
}

function licenseSection(matches, token, reference) {
  const section = element("section", undefined, "labels");
  const head = element("div", undefined, "labels-head");
  const heading = element("div");
  heading.append(element("h2", "TFDA 藥證／仿單入口"), element("p", "依實際許可證開啟食藥署官方頁面；仿單全文於展開時載入。"));
  head.append(heading, element("span", "TFDA", "source-tag"));
  const body = element("div", undefined, "label-body");
  const note = element("p", undefined, "source-note");
  const list = element("div", undefined, "label-list");
  const more = element("button", "載入更多結果", "load-more");
  more.id = "load-more";
  more.type = "button";
  let shown = 0;
  function showMore() {
    const end = Math.min(shown + 50, matches.length);
    for (const item of matches.slice(shown, end)) list.append(labelCard(item, token, reference));
    shown = end;
    note.textContent = `找到 ${matches.length} 張，已顯示 ${shown} 張。官方入口不代表已取得電子仿單全文，也不代表符合健保給付。`;
    more.hidden = shown >= matches.length;
  }
  more.addEventListener("click", showMore);
  showMore();
  body.append(note, list, more);
  section.append(head, body);
  return section;
}

async function renderRoute() {
  const token = ++generation;
  routeSearch = queryKey();
  resultTabs = undefined;
  input.value = new URLSearchParams(location.search).get("q") ?? new URLSearchParams(location.search).get("license") ?? "";
  results.replaceChildren();
  if (!input.value.trim() && !new URLSearchParams(location.search).has("license")) {
    status.textContent = "請輸入至少 2 個字元的藥名、成分或代碼。";
    const empty = element("div", undefined, "panel empty");
    empty.append(element("h2", "請輸入查詢條件"), element("p", "一次搜尋，分別查看健保給付原文與藥證／仿單入口。"));
    resultTabs = createResultTabs(empty, empty.cloneNode(true));
    resultTabs.setScope();
    return;
  }
  status.textContent = "查詢中…";
  try {
    const documents = await catalog();
    if (token !== generation) return;
    const params = new URLSearchParams(location.search);
    let matches;
    if (params.has("license")) {
      matches = documents.filter(item => normalized(item.license_no) === normalized(params.get("license")));
      if (!matches.length) throw new Error("查無此有效藥證，請核對許可證字號。");
    } else matches = lookup(documents, params.get("q"));
    const candidate = params.has("license") ? "" : normalized(params.get("q")).toUpperCase();
    const byCode = /^[A-Z0-9]{10}$/u.test(candidate) ? await nhiIndex() : null;
    if (token !== generation) return;
    const exact = byCode?.exact?.[candidate];
    if (exact) matches = documents.filter(doc => doc.license_no === exact.license);
    else if (byCode?.exact && byCode.items[candidate]) {
      status.textContent = "資料日無此健保碼的有效品項，請至健保署確認給付效期。";
      return;
    }
    const reference = labelReference(candidate, byCode);
    if (reference) {
      const drug = documents.find(item => item.license_no === reference.license);
      if (!drug) {
        status.textContent = "目前藥證清單查無此代碼對應的許可證，請至食藥署確認。";
        return;
      }
      // 同張藥證可能另有不同計價單位。不要沿用其他代碼的給付或異動資料。
      const nhi = element("section", undefined, "panel");
      nhi.append(element("p", `健保品項檔未收錄 ${candidate}，無法確認給付規定。請切換到「仿單」查看藥品資料。`),
        externalLink("健保署即時品項查詢", NHI_ITEMS));
      const labels = licenseSection([drug], token, { ...reference, code: candidate });
      resultTabs = createResultTabs(nhi, labels, 1);
      resultTabs.setScope();
      updateNhiMeta(byCode);
      status.textContent = `${candidate} 對應 1 張藥證，僅供查詢仿單。給付情形請另行確認。`;
      revealHash();
      return;
    }
    if (!matches.length && !exact) {
      const alternatives = suggestions(documents, params.get("q"));
      status.textContent = "查無符合的藥證。此處只比對藥品基本資料，不查仿單內文。";
      if (alternatives.length) {
        status.textContent = "查無符合的藥證。點選相近拼法重新查詢，請核對藥名與規格。";
        const choices = element("div", undefined, "panel suggestions");
        for (const word of alternatives) {
          const button = element("button", word);
          button.type = "button";
          button.addEventListener("click", () => search(word));
          choices.append(button);
        }
        results.append(choices);
      }
      return;
    }
    const nhi = element("section", undefined, "nhi-results");
    nhi.setAttribute("aria-label", "健保給付章節");
    const panel = matches.length ? licenseSection(matches, token)
      : element("p", [exact.name || candidate, "未對應到唯一有效藥證，請核對健保條文及品項。"].join("｜"), "panel empty");
    resultTabs = createResultTabs(nhi, panel, matches.length);
    let grouped;
    try {
      const index = await nhiIndex();
      if (token !== generation) return;
      updateNhiMeta(index);
      grouped = exact ? groupItems((matches.length ? matches : [{}]).map(item => ({ ...item, nhi_codes: [candidate] })),
        { items: { [candidate]: [exact] } }) : groupItems(matches, index);
      let rules;
      let ruleError;
      const needed = [...grouped.groups.keys()].filter(number => number && !index.missing_chapters?.includes(number));
      if (index.available && needed.length) {
        try {
          rules = await nhiRules();
          if (rules.meta.version_date !== index.meta?.version_date || rules.meta.docx_sha256 !== index.meta?.docx_sha256) {
            throw new Error("健保條文與對照資料版本不一致，請重新整理或至健保署確認。");
          }
        } catch (error) { ruleError = error instanceof Error ? error.message : "健保條文讀取失敗。"; }
      }
      if (token !== generation) return;
      for (const [chapter, items] of [...grouped.groups].sort(([a], [b]) => a.localeCompare(b, "en", { numeric: true }))) {
        const missing = chapter && (index.missing_chapters?.includes(chapter) || (index.available && !rules?.chapters[chapter]));
        nhi.append(renderGroup(chapter, items, rules?.chapters[chapter], ruleError || (missing ? `保留的健保規定未含章節 ${chapter}，請至健保署確認。` : "")));
      }
      if (grouped.problems.size) nhi.prepend(element("p", `健保對照資料缺少或無法解析代碼 ${[...grouped.problems].join("、")}，請至健保署確認。`, "rule-missing"));
      if (!grouped.groups.size && !grouped.problems.size) nhi.append(element("div", "此查詢未連結健保章節；健保品項檔未列給付規定章節，仍須核對官方通則。", "panel empty"));
    } catch (error) {
      if (token !== generation) return;
      const message = error instanceof Error ? error.message : "健保對照資料讀取失敗。";
      nhi.append(element("p", message, "rule-missing"));
      showNhiNotice(null, message);
    }
    if (token !== generation) return;
    resultTabs.setScope(grouped);
    const codeCount = exact ? 1 : new Set(matches.flatMap(item => item.nhi_codes)).size;
    const chapterCount = grouped && !grouped.problems.size ? `${[...grouped.groups.keys()].filter(Boolean).length} 個` : "無法確認";
    resultTabs.counts(grouped ? [...grouped.groups.keys()].filter(Boolean).length : 0);
    status.textContent = `本次對應健保碼 ${codeCount} 筆、給付章節 ${chapterCount}；TFDA 藥證／仿單入口品項 ${matches.length} 張。`;
    revealHash();
  } catch (error) {
    if (token === generation) status.textContent = error instanceof Error ? error.message : "查詢失敗，請稍後重試。";
  }
}

function search(value) {
  const url = new URL(location.href);
  url.search = new URLSearchParams({ q: value.trim(), tab: selectedTab() }).toString();
  url.hash = "";
  navigate(url);
}

// Sandboxed embeds may block native form submission before "submit" fires.
function runSearch(event) {
  event.preventDefault();
  search(input.value);
}
input.addEventListener("keydown", event => {
  if (event.key !== "Enter" || event.isComposing || event.keyCode === 229) return;
  if (event.repeat) { event.preventDefault(); return; }
  runSearch(event);
});
form.querySelector('button[type="submit"]').addEventListener("click", runSearch);
form.addEventListener("submit", runSearch);
window.addEventListener("popstate", () => {
  if (routeSearch !== queryKey()) renderRoute();
  else { resultTabs?.activate(selectedTab(), false); revealHash(); }
});

function validCalendarDate(value) {
  if (!/^\d{4}-\d{2}-\d{2}$/u.test(value)) return false;
  const parsed = new Date(`${value}T00:00:00Z`);
  return !Number.isNaN(parsed.valueOf()) && parsed.toISOString().slice(0, 10) === value;
}

function showFreshnessWarning(value) {
  const date = taipeiTime(value).slice(0, 10);
  const today = taipeiTime(new Date().toISOString()).slice(0, 10);
  let warning = "";
  if (!validCalendarDate(date)) warning = "注意：無法確認官方資料更新日期。請先到官方來源核對，再用於工作。";
  else {
    const age = Math.round((Date.parse(`${today}T00:00:00Z`) - Date.parse(`${date}T00:00:00Z`)) / 86_400_000);
    if (age < -1) warning = "注意：官方資料日期晚於今天，日期可能有誤。請先到官方來源核對。";
    else if (age > 14) warning = `注意：這個網站的官方資料已 ${age} 天沒有更新。請先到官方來源核對，再用於工作。`;
  }
  freshnessWarning.textContent = warning;
  freshnessWarning.hidden = !warning;
  return validCalendarDate(date) ? date : "日期未提供";
}

Promise.all([
  loadJson("./data/manifest.json", "版本資料讀取失敗"),
  loadJson("./data/coverage.json", "涵蓋資料讀取失敗"),
]).then(([manifest, coverage]) => {
  if (manifest.schema_version !== 1 || coverage.schema_version !== 1
    || !Number.isInteger(manifest.document_count) || coverage.document_count !== manifest.document_count
    || [coverage.searchable_text_documents, coverage.metadata_only_documents].some(value => !Number.isInteger(value) || value < 0)
    || coverage.searchable_text_documents + coverage.metadata_only_documents !== coverage.document_count) throw new Error("版本與涵蓋資料不一致");
  const date = showFreshnessWarning(manifest.data_retrieved_at);
  document.querySelector("#snapshot-date").textContent = `藥品資料擷取（台灣時間） ${taipeiTime(manifest.data_retrieved_at) || date}`;
  coverageSummary.textContent = `結構化仿單 ${coverage.searchable_text_documents}／有效藥證 ${coverage.document_count}（${(coverage.document_count ? coverage.searchable_text_documents / coverage.document_count * 100 : 0).toFixed(2)}%）`;
  const fingerprint = /^[a-f0-9]{64}$/u.test(manifest.dataset_sha256 ?? "") ? manifest.dataset_sha256.slice(0, 12) : "未提供";
  dataVersion.textContent = `藥品資料擷取日（台灣）：${date}｜${manifest.document_count.toLocaleString("zh-TW")} 份｜指紋 ${fingerprint}`;
}).catch(() => {
  showFreshnessWarning("");
  coverageSummary.textContent = "資料涵蓋：無法讀取，請勿假設資料完整。";
  dataVersion.textContent = "資料版本：無法讀取，請勿據此判斷資料已更新。";
});
nhiIndex().then(updateNhiMeta).catch(error => showNhiNotice(null, error.message));
renderRoute();
