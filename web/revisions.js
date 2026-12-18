const NOTICES = "https://www.nhi.gov.tw/ch/lp-3258-1.html";

function node(tag, text, className) {
  const el = document.createElement(tag);
  if (className) el.className = className;
  if (text) el.textContent = text;
  return el;
}

function source(title, href) {
  const a = node("a", title);
  a.href = href;
  a.target = "_blank";
  a.rel = "noopener noreferrer";
  return a;
}

export function taipeiTime(value) {
  if (typeof value !== "string" || !/(Z|[+-]\d\d:\d\d)$/u.test(value) || !Number.isFinite(Date.parse(value))) return "";
  const parts = new Intl.DateTimeFormat("sv-SE", {
    timeZone: "Asia/Taipei", year: "numeric", month: "2-digit", day: "2-digit",
    hour: "2-digit", minute: "2-digit", hourCycle: "h23",
  });
  return parts.format(new Date(value));
}

function validDate(s) {
  return /^\d{4}-\d{2}-\d{2}$/u.test(s) && Number.isFinite(Date.parse(s))
    && new Date(s).toISOString().slice(0, 10) === s;
}

export function validateNotices(data) {
  if (!validDate(data?.reviewed) || !Array.isArray(data.notices) || !data.notices.length) throw new Error("缺少公告");
  for (const n of data.notices) {
    if (!/^https:\/\/www\.nhi\.gov\.tw\/ch\/cp-[\w-]+\.html$/u.test(n.url)
      || !/^https:\/\/www\.nhi\.gov\.tw\/ch\/dl-[\w-]+\.pdf$/u.test(n.pdf)
      || ![n.posted, n.effective, n.issued].every(validDate) || n.posted > data.reviewed
      || !n.topic || !n.number || !n.changes?.length || n.changes.length !== n.chapters.length) {
      throw new Error("公告欄位不完整");
    }
    for (const c of n.changes) {
      if (!n.chapters.includes(c.chapter) || !Number.isInteger(c.page) || c.page < 1
        || !/^\d+(?:\.\d+)+$/u.test(c.chapter)) throw new Error("章節不符");
      for (const [i, text] of [c.before, c.after].entries()) {
        if (!text.startsWith(c.chapter + ".")) throw new Error("對照內容缺漏");
        let cursor = 0;
        for (const [start, end] of c.highlights[i]) {
          if (![start, end].every(Number.isInteger) || start < cursor || end <= start || end > [...text].length) {
            throw new Error("差異範圍不符");
          }
          cursor = end;
        }
      }
    }
  }
  return data;
}

function column(title, text, spans) {
  const section = node("section");
  const body = node("p");
  const chars = [...text];
  let cursor = 0;
  for (const [start, end] of spans) {
    body.append(chars.slice(cursor, start).join(""), node("mark", chars.slice(start, end).join("")));
    cursor = end;
  }
  body.append(chars.slice(cursor).join(""));
  section.append(node("h4", title), body);
  return section;
}

function noticeCard(n, chapters, today) {
  const card = node("article", "", "revision group");
  const heading = node("div", "", "group-head");
  const info = node("div");
  info.append(node("h3", n.topic), node("p", n.number + "　發文日 " + n.issued));
  heading.append(info, node("span", today < n.effective ? "尚未生效" : "已屆生效日", "revision-state"));
  const dates = node("div", "", "revision-dates");
  for (const [label, value] of [["公告日", n.posted], ["生效日", n.effective]]) {
    const item = node("span", label);
    const time = node("time", value);
    time.dateTime = value;
    item.append(time);
    dates.append(item);
  }
  const links = node("div", "", "links");
  links.append(source("官方公告", n.url), source("修訂對照表 PDF", n.pdf));
  dates.append(links);
  card.append(heading, dates);
  for (const c of n.changes) {
    const detail = node("details", "", "revision-detail");
    const matched = chapters.includes(c.chapter);
    const title = node("summary", "第 " + c.chapter + " 章　修訂前後對照");
    if (matched) title.append(node("span", "本次查詢章節", "pill"));
    const grid = node("div", "", "revision-columns");
    grid.append(column("修訂前", c.before, c.highlights[0]), column("修訂後", c.after, c.highlights[1]));
    const note = node("p", "底色標示程式比對的文字差異。「略」沿用附件，排版與上標請核對", "revision-note");
    note.append(source("官方對照表第 " + c.page + " 頁起", n.pdf + "#page=" + c.page));
    detail.append(title, note, grid);
    card.append(detail);
  }
  return card;
}

let pending;
async function renderBulletins(panel, scope) {
  panel.replaceChildren(node("p", "讀取給付異動公告中…"));
  try {
    pending ??= fetch("./nhi-revisions.json", { cache: "no-cache" }).then(response => {
      if (!response.ok) throw new Error("無法下載公告");
      return response.json();
    }).then(validateNotices);
    const { reviewed, notices } = await pending;
    const today = taipeiTime(new Date().toISOString()).slice(0, 10);
    const chapters = scope?.chapters ?? [];
    const matches = notices.filter(n => n.chapters.some(ch => chapters.includes(ch)));
    const intro = node("div", "", "revision-intro panel");
    const heading = node("h2");
    const note = node("p", "核對至 " + reviewed + "，僅收錄已核對的 " + notices.length
      + " 份公告，未涵蓋所有異動。生效日依修訂附件，後續更正請查");
    note.append(source("健保署法規公告", NOTICES), "。");
    intro.append(heading, note);
    const cards = node("div");
    panel.replaceChildren(intro, cards);
    function show(list, title) {
      heading.textContent = title;
      cards.replaceChildren(...list.map(n => noticeCard(n, chapters, today)));
    }
    if (!scope) {
      show(notices, "全部已收錄公告");
      return;
    }
    const context = node("p", scope.incomplete || !chapters.length
      ? "查詢結果的章節資料不完整，請另查官方公告。"
      : "依本次給付章號比對，章號相符不代表每個品項都受影響。");
    const toggle = node("button", "", "revision-toggle");
    toggle.type = "button";
    intro.append(context, toggle);
    let all = false;
    function filter() {
      const noMatch = scope.incomplete || !chapters.length ? "無法確認有無異動" : "已收錄公告中未找到相符章節";
      show(all ? notices : matches, all ? "全部已收錄公告" : matches.length ? "相符章節的公告（" + matches.length + " 份）" : noMatch);
      toggle.textContent = all ? "返回本次查詢" : "查看全部已收錄公告";
    }
    toggle.addEventListener("click", () => { all = !all; filter(); });
    filter();
  } catch {
    pending = undefined;
    const retry = node("button", "重新讀取", "revision-toggle");
    retry.type = "button";
    retry.addEventListener("click", () => renderBulletins(panel, scope));
    panel.replaceChildren(node("p", "公告資料讀取或驗證失敗，無法判斷異動。", "rule-missing"),
      source("健保署法規公告", NOTICES), retry);
  }
}
function inScope(key, scope) {
  if (!scope || key === "通則" || key === "附表") return true;
  return scope.chapters.some(ch => ch === key || ch.startsWith(key + ".")
    || key.startsWith(ch + ".") || key === "第" + ch.split(".")[0] + "節");
}

export function validateHistory(versions) {
  if (!Array.isArray(versions)) throw new Error("歷史版本格式異常");
  let last = "";
  for (const v of versions) {
    if (!validDate(v.version) || v.version <= last || ![v.docx_sha256, v.text_sha256].every(
      hash => /^[a-f0-9]{64}$/u.test(hash)) || !Array.isArray(v.changes) || (!last && v.changes.length)) {
      throw new Error("版本順序或資料異常");
    }
    for (const c of v.changes) {
      if (!/^(?:\d{1,2}(?:\.\d{1,3}){1,5}|通則|附表|第\d{1,2}節)$/u.test(c.chapter)
          || !["新增", "移除", "修改"].includes(c.kind)) throw new Error("版本異動格式異常");
    }
    last = v.version;
  }
  return versions;
}

async function wordData(path) {
  const response = await fetch("./data/nhi/" + path, { cache: "no-cache" });
  if (!response.ok) throw new Error("讀取失敗");
  return response.json();
}

function wordComparison(pair) {
  const detail = node("details", "", "revision-detail");
  const summary = node("summary", pair.kind + "　" + pair.chapter + "　" +
    (pair.after || pair.before).split("\n")[0].replace(/^\s*\d+(\.\d+)+\.\s*/u, "").slice(0, 60));
  const grid = node("div", "", "revision-columns");
  detail.addEventListener("toggle", () => {
    if (!detail.open || grid.childElementCount) return;
    grid.append(column("前版", pair.before || "前版未列此段", pair.highlights[0]),
      column("新版", pair.after || "新版未列此段", pair.highlights[1]));
  });
  detail.append(summary, grid);
  return detail;
}

async function renderHistory(area, scope) {
  area.setAttribute("aria-label", "Word 版本比對");
  area.replaceChildren(node("p", "正在讀取健保署 Word 歷史版本…"));
  try {
    const versions = validateHistory(await wordData("word-history.json"));
    if (!versions.length) {
      area.replaceChildren(node("p", "尚未建立 Word 比對基準，請查閱下方官方公告。"));
      return;
    }
    const top = node("div", "", "word-heading");
    const title = node("h2", "健保署 Word 版本比對");
    const picker = node("select");
    picker.setAttribute("aria-label", "選擇 Word 版本");
    for (const v of [...versions].reverse()) {
      const option = node("option", v.version + (v === versions[0] ? "（基準）" : " 版"));
      option.value = v.version;
      picker.append(option);
    }
    top.append(title, picker);
    const output = node("div");
    area.replaceChildren(top, output);
    let request = 0;
    async function show() {
      const token = ++request;
      const index = versions.findIndex(v => v.version === picker.value);
      const v = versions[index], old = versions[index - 1];
      const links = node("div", "", "links");
      for (const entry of [old, v].filter(Boolean)) {
        const a = source(entry.version + " 條文文字檔", "./data/nhi/versions/" + entry.version + ".txt");
        a.download = "健保給付規定-" + entry.version + ".txt";
        links.append(a);
      }
      links.append(source("健保署完整給付規定", "https://www.nhi.gov.tw/ch/np-2508-1.html"));
      const body = node("div");
      output.replaceChildren(body, links);
      if (!old) {
        body.append(node("p", "此版為首次留存的比對基準。下次取得新版後，這裡會列出文字差異。"));
        return;
      }
      const relevant = v.changes.filter(c => inScope(c.chapter, scope));
      body.append(node("p", "版本日期 " + old.version + " → " + v.version + "　共 " +
        v.changes.length + " 段變動。公告日與生效日請另查官方公告。"));
      const dates = node("div", "", "word-dates");
      dates.append(node("span", "公告日　待核對"), node("span", "生效日　待核對"));
      body.append(dates);
      if (!v.changes.length) {
        body.append(node("p", "兩版擷取文字在合併連續空白後相同。"));
        return;
      }
      const list = node("div");
      body.append(list);
      async function load(all) {
        list.replaceChildren(node("p", "載入對照中…"));
        try {
          const data = await wordData("versions/" + v.version + ".json");
          if (request !== token) return;
          if (data.version !== v.version || data.previous !== old.version || data.pairs.length !== v.changes.length
            || data.pairs.some((c, i) => c.chapter !== v.changes[i].chapter || c.kind !== v.changes[i].kind
              || typeof c.before !== "string" || typeof c.after !== "string"
              || !Array.isArray(c.highlights) || c.highlights.length !== 2
              || [c.before, c.after].some((text, j) => {
                const length = [...text].length;
                let last = 0;
                return c.highlights[j].some(([a, b]) => {
                  const invalid = !Number.isInteger(a) || !Number.isInteger(b) || a < last || b <= a || b > length;
                  last = b;
                  return invalid;
                });
              }))) throw new Error("章節版本不一致");
          const pairs = data.pairs.filter(c => all || inScope(c.chapter, scope));
          list.replaceChildren(node("p", pairs.length
            ? "顯示 " + pairs.length + " 段。底色標示異動行，章號移動或排版也可能造成差異。"
            : "未比對到相關章節，仍須核對完整規定。"));
          if (scope && relevant.length < v.changes.length) {
            const toggle = node("button", all ? "返回查詢範圍" : "查看該版全部差異", "revision-toggle");
            toggle.type = "button";
            toggle.addEventListener("click", () => load(!all));
            list.append(toggle);
          }
          list.append(...pairs.map(wordComparison));
        } catch {
          list.replaceChildren(node("p", "版本對照讀取失敗，請核對原文。", "rule-missing"));
          const retry = node("button", "重試版本對照", "revision-toggle");
          retry.type = "button";
          retry.addEventListener("click", () => load(all));
          list.append(retry);
        }
      }
      await load(false);
    }
    picker.addEventListener("change", show);
    await show();
  } catch {
    const retry = node("button", "重試歷史版本", "revision-toggle");
    retry.type = "button";
    retry.addEventListener("click", () => renderHistory(area, scope));
    area.replaceChildren(node("p", "Word 版本資料讀取失敗，無法確認異動。", "rule-missing"), retry);
  }
}

export function renderRevisions(panel, scope) {
  const archive = node("section", "", "word-history revision-intro panel");
  const bulletins = node("section");
  bulletins.setAttribute("aria-label", "已核對的官方公告");
  panel.replaceChildren(archive, bulletins);
  renderHistory(archive, scope);
  renderBulletins(bulletins, scope);
}
