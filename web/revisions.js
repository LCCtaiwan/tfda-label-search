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
export async function renderRevisions(panel, scope) {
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
    retry.addEventListener("click", () => renderRevisions(panel, scope));
    panel.replaceChildren(node("p", "公告資料讀取或驗證失敗，無法判斷異動。", "rule-missing"),
      source("健保署法規公告", NOTICES), retry);
  }
}
