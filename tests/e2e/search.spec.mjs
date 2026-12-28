import { expect as baseExpect, test } from "@playwright/test";
import { verifyDeployment } from "../../scripts/verify-deployed.mjs";

test.setTimeout(90_000);
const expect = baseExpect.configure({ timeout: 15_000 });
const license = "測試藥證字第000001號";
const secondLicense = "測試藥證字第000002號";
const noLabel = "測試藥證字第000004號";
const card = (page, number = license) => page.locator(`.label-row[data-license="${number}"]`);
const ruleSource = "1.1. 合成測試條文\n1. 原始大項\n(1) 原始子項\nⅠ. 原始細項\nA. 同層細項\n（2）仍保留事前審查原文，不作特別標示。\n";

async function complete(page) {
  await expect(page.locator("#status")).toHaveText(/^本次對應健保碼/u);
}
async function search(page, query) {
  await page.locator("#query").fill(query);
  await page.getByRole("button", { name: "查詢", exact: true }).click();
  await expect(page).toHaveURL(url => url.searchParams.get("q") === query && !url.searchParams.has("license"));
  await expect(page.locator("#status")).toHaveText(/^(本次對應健保碼|查無符合的藥證|請輸入 2 到 100 個字元)/u);
}
async function selectTab(page, name = "label") {
  await page.locator(`#tab-${name}`).click();
  await expect(page.locator(`#tab-${name}`)).toHaveAttribute("aria-selected", "true");
}
async function openLabel(page, number = license) {
  await selectTab(page);
  await card(page, number).locator(".label-full > summary").click();
  await expect(card(page, number).locator(".label-status")).toHaveText(`已載入仿單：${number}`);
}
async function mockRules(page, text = ruleSource) {
  await page.route("**/data/nhi/rules.json", async route => {
    const response = await route.fetch();
    const rules = await response.json();
    rules.chapters["1.1"].text = text;
    await route.fulfill({ response, json: rules });
  });
}

test.beforeEach(async ({ page, context }) => {
  await context.route(/^https?:\/\//u, async route => {
    const url = new URL(route.request().url());
    if (url.origin !== "http://127.0.0.1:4173") throw new Error(`離線測試禁止外部請求：${url.origin}`);
    await route.fallback();
  });
  await page.clock.setFixedTime("2026-09-16T08:00:00+08:00");
  await page.goto("/");
  await expect(page.locator("#status")).toHaveText("請輸入至少 2 個字元的藥名、成分或代碼。");
});

test("深色頁首、黃色提醒與統計標籤沿用舊頁風格，首頁沒有載入仿單", async ({ page }) => {
  await expect(page).toHaveTitle("健保給付與電子仿單查詢");
  await expect(page.locator("body > header h1")).toHaveText("健保給付與電子仿單查詢");
  await expect(page.locator("body > header")).toHaveCSS("background-color", "rgb(21, 49, 58)");
  await expect(page.locator(".notice")).toHaveCSS("background-color", "rgb(255, 245, 216)");
  await expect(page.locator(".notice span")).toHaveText("申報或臨床使用前，仍須查閱最新官方公告。請勿輸入病人資料。");
  await expect(page.locator("footer")).toContainText("非官方查詢工具");
  await expect(page.locator("input")).toHaveCount(1);
  await expect(page.locator("#nhi-version-stat")).toContainText("115.7.23");
  await expect(page.locator("#chapter-count")).toHaveText("已解析 5 章");
  await expect(page.locator("#snapshot-date")).toContainText("2026-09-15");
  await expect(page.locator("#coverage-summary")).toContainText("結構化仿單 113／有效藥證 114");
  await expect(page.locator(".label-section")).toHaveCount(0);
  await expect(page.locator('input[type="checkbox"], mark')).toHaveCount(0);
});

test("查詢規則不變：藥證、藥名、全形、健保碼、ATC 都只有原本一張藥證", async ({ page }) => {
  const requests = [];
  page.on("request", request => { if (request.url().includes("/data/documents/")) requests.push(request.url()); });
  for (const q of [license, "甲測試錠", "ａｌｐｈａ ｔｅｓｔ", "a000000001", "ａ０１ａａ０１"]) {
    await page.goto(`/?q=${encodeURIComponent(q)}`);
    await complete(page);
    await expect(page.locator("#query")).toHaveValue(q);
    await expect(page.locator(".label-row")).toHaveCount(1);
    await expect(card(page)).toContainText("ALPHA TEST TABLETS");
    await expect(card(page)).toContainText("成分：TEST INGREDIENT");
    await expect(card(page)).toContainText("ATC：A01AA01");
    await expect(page.locator(".group[data-chapter='1.1']")).toHaveCount(1);
    await expect(card(page).locator(".label-full")).not.toHaveAttribute("open", "");
  }
  expect(requests).toEqual([]);
});

test("代碼補查只顯示對應仿單，不能沿用同張藥證的其他給付章節", async ({ page }) => {
  const number = "衛署菌疫輸字第000760號";
  await page.route("**/data/catalog.json", async route => {
    const catalog = await (await route.fetch()).json();
    const row = catalog.rows.find(item => item[0] === license);
    row[0] = number;
    await route.fulfill({ json: catalog });
  });
  await page.route("**/data/nhi/index.json", async route => {
    const index = await (await route.fetch()).json();
    await route.fulfill({ json: { ...index, exact: {} } });
  });
  await page.goto("/?q=kc00760299&tab=label");
  await expect(card(page, number)).toBeVisible();
  await expect(card(page, number)).toContainText("查詢代碼：KC00760299");
  await expect(card(page, number)).not.toContainText("A000000001");
  await expect(page.locator("#status")).toContainText("僅供查詢仿單");
  await selectTab(page, "nhi");
  await expect(page.locator("#panel-nhi")).toContainText("無法確認給付規定");
  await expect(page.locator(".group")).toHaveCount(0);
  await page.goto("/?q=B024648100&tab=label");
  await expect(page.locator("#status")).toContainText("查無此代碼對應的許可證");
  await expect(page.locator(".label-row")).toHaveCount(0);
});

test("搜尋後預設去重章節分頁，品項折疊列出代碼與全部對應藥證", async ({ page }) => {
  await search(page, "TEST INGREDIENT");
  await expect(page.locator("#status")).toHaveText("本次對應健保碼 3 筆、給付章節 1 個；TFDA 藥證／仿單入口品項 2 張。");
  await expect(page.locator(".group")).toHaveCount(1);
  await expect(page.locator(".group .chapter")).toHaveText("1.1");
  await expect(page.locator(".group .group-head p").first()).toHaveText("3 個符合品項");
  await expect(page.getByRole("heading", { name: "TFDA 藥證／仿單入口", exact: true })).toBeHidden();
  const position = await page.locator("#results").evaluate(node => [...node.children].map(child => child.className));
  expect(position).toEqual(["result-tabs", "nhi-results", "labels", "revision-results"]);
  const items = page.locator(".group .items > details");
  await expect(items).not.toHaveAttribute("open", "");
  await items.locator("summary").click();
  await expect(items.locator(".item-row")).toHaveCount(3);
  for (const code of ["A000000001", "A000000002", "A000000006"]) await expect(items).toContainText(code);
  for (const number of [license, secondLicense]) await expect(items).toContainText(number);
  await expect(page.getByRole("link", { name: "開啟健保署章節 PDF" })).toHaveAttribute("href", "https://info.nhi.gov.tw/rule");
  await expect(page.getByRole("link", { name: "健保署即時品項查詢" })).toHaveAttribute("href", "https://info.nhi.gov.tw/INAE3000/INAE3000S01?type=app");
  await selectTab(page);
  await expect(page.locator(".labels")).toContainText("TFDA 核准適應症");
  await expect(card(page, secondLicense).locator(".indication-text")).toHaveText("來源未提供");
  await expect(page.locator(".labels")).not.toContainText("劑型：");
});

test("健保原文依條款層級縮排且逐字不變，捲動框可收合；沒有勾選或事前審查標示", async ({ page }) => {
  await mockRules(page);
  await page.goto(`/?license=${encodeURIComponent(license)}`);
  await complete(page);
  const text = page.locator(".rule-text");
  expect(await text.textContent()).toBe(ruleSource);
  await expect(text.locator(".chapter-title")).toHaveCount(1);
  await expect(text.locator(".section")).toHaveCount(1);
  await expect(text.locator(".subsection")).toHaveCount(2);
  await expect(text.locator(".detail")).toHaveCount(2);
  const padding = async name => text.locator(`.${name}`).first().evaluate(node => parseFloat(getComputedStyle(node).paddingLeft));
  expect(await padding("subsection")).toBeGreaterThan(await padding("section"));
  expect(await padding("detail")).toBeGreaterThan(await padding("subsection"));
  await expect(text).toHaveCSS("max-height", "520px");
  await expect(text).toHaveCSS("overflow-y", "auto");
  await expect(page.locator('input[type="checkbox"], mark, .nhi-prior-review-tag')).toHaveCount(0);
  await expect(text).toContainText("仍保留事前審查原文，不作特別標示。");
  const summary = page.getByText("健保給付條文（1.1）", { exact: true });
  await summary.click();
  await expect(text).toBeHidden();
  await summary.click();
  await expect(text).toBeVisible();
});

test("仿單只在展開時 fetch，重開不重抓，多張同時開啟也沒有重複章節 id", async ({ page }) => {
  const requests = [];
  page.on("request", request => { if (request.url().includes("/data/documents/")) requests.push(request.url()); });
  await search(page, "TEST INGREDIENT");
  await expect(page.locator(".label-full")).toHaveCount(2);
  expect(requests).toHaveLength(0);
  await openLabel(page);
  expect(requests).toHaveLength(1);
  await expect(card(page).locator(".label-version")).toHaveText("仿單版本：1｜仿單日期：2026-09-01");
  await expect(card(page).locator(".original-text").nth(0)).toHaveText("懷孕期間使用前應諮詢醫療人員。");
  await expect(card(page).locator(".original-text").nth(1)).toHaveText("可能發生噁心（Nausea）。");
  await expect(card(page).locator(".original-text").nth(2)).toHaveText("腎功能不全者應調整劑量。");
  await card(page).locator(".label-full > summary").click();
  await card(page).locator(".label-full > summary").click();
  await expect(card(page).locator(".label-version")).toBeVisible();
  expect(requests).toHaveLength(1);
  await openLabel(page, secondLicense);
  expect(requests).toHaveLength(2);
  const ids = await page.locator(".label-section").evaluateAll(nodes => nodes.map(node => node.id));
  expect(new Set(ids).size).toBe(5);
});

test("展開仿單保留目錄、捷徑、全部展開收合與鍵盤操作，原文留在 DOM", async ({ page }) => {
  await page.goto(`/?license=${encodeURIComponent(license)}`);
  await complete(page);
  await openLabel(page);
  const current = card(page);
  await current.getByRole("link", { name: "全部章節", exact: true }).click();
  const toc = current.getByRole("navigation", { name: "仿單章節目錄" });
  await expect(toc.locator("a")).toHaveCount(3);
  const link = toc.locator("a").nth(1);
  const href = await link.getAttribute("href");
  expect(href).toMatch(/^#doc-[a-f0-9]{20}-section-2$/u);
  await link.click();
  await expect(page.locator(href)).toHaveAttribute("open", "");
  await expect(page).toHaveURL(/#doc-[a-f0-9]{20}-section-2$/u);
  await current.getByRole("button", { name: "全部展開", exact: true }).click();
  await expect(current.locator(".label-section[open]")).toHaveCount(3);
  await current.getByRole("button", { name: "全部收合", exact: true }).click();
  await expect(current.locator(".label-section[open]")).toHaveCount(0);
  await expect(current.locator(".original-text")).toHaveCount(3);
  const summary = current.locator(".label-section > summary").first();
  await summary.focus();
  await page.keyboard.press("Enter");
  await expect(current.locator(".label-section[open]")).toHaveCount(1);
  await page.keyboard.press("Space");
  await expect(current.locator(".label-section[open]")).toHaveCount(0);
  await page.goto(`/?license=${encodeURIComponent(license)}${href}`);
  await expect(card(page).locator(".label-status")).toHaveText(`已載入仿單：${license}`);
  await expect(page.locator(href)).toHaveAttribute("open", "");
  await page.reload();
  await expect(page.locator(href)).toBeInViewport();
});

test("license 深連結只顯示該藥證及其章節，無結構化仿單者只有官方入口", async ({ page }) => {
  const requests = [];
  page.on("request", request => { if (request.url().includes("/data/documents/")) requests.push(request.url()); });
  await page.goto(`/?license=${encodeURIComponent(noLabel)}&q=${encodeURIComponent(license)}`);
  await complete(page);
  await expect(page.locator(".label-row")).toHaveCount(1);
  await expect(card(page, noLabel)).toContainText("丁測試口服液");
  await expect(card(page, noLabel).locator(".label-full")).toHaveCount(0);
  await selectTab(page);
  await expect(card(page, noLabel).getByRole("link", { name: "官方仿單入口" })).toHaveAttribute("href", `https://mcp.fda.gov.tw/im_detail_1/${encodeURIComponent(noLabel)}`);
  await expect(page.locator(".group[data-chapter='1.1']")).toHaveCount(1);
  await expect(page.locator(".group[data-chapter='']")).toContainText("健保品項檔未列給付規定章節");
  await expect(page.locator(".group[data-chapter='1.1'] .group-head p").first()).toHaveText("1 個符合品項");
  expect(requests).toEqual([]);
});

test("已核對的 TFDA 外連保留仿單清單，擬稿不直連 PDF", async ({ page }) => {
  const pdf = "衛署藥製字第044124號";
  const draft = "衛署藥製字第057982號";
  await page.route("**/data/catalog.json", async route => {
    const response = await route.fetch();
    const json = await response.json();
    const row = json.rows.find(item => item[0] === noLabel);
    json.rows.push(...[pdf, draft].map(number => [number, ...row.slice(1)]));
    json.document_count = json.rows.length;
    await route.fulfill({ response, json });
  });
  for (const number of [pdf, draft]) {
    await page.goto(`/?license=${encodeURIComponent(number)}&tab=label`);
    const result = card(page, number);
    const list = result.getByRole("link", { name: "TFDA 仿單清單" });
    await expect(list).toHaveAttribute("href", `https://mcp.fda.gov.tw/im_detail_1/${encodeURIComponent(number)}`);
    const direct = result.getByRole("link", { name: "TFDA 仿單 PDF" });
    if (number === draft) {
      await expect(result).toContainText("擬稿");
      await expect(direct).toHaveCount(0);
    } else {
      await expect(direct).toHaveAttribute("href", "https://mcp.fda.gov.tw/insert/pdfcasefile/i_38e7fa15-bb8b-4164-b0ed-494254dc6b20?c=2");
      await expect(direct).toHaveAttribute("rel", "noopener noreferrer");
    }
  }
});

test("查詢、藥證深連結與其他查詢支援上一頁下一頁", async ({ page }) => {
  await search(page, "TEST INGREDIENT");
  await selectTab(page);
  const listUrl = page.url();
  await card(page).locator(".label-name > a").click();
  await complete(page);
  await expect(page.locator(".label-row")).toHaveCount(1);
  const detailUrl = page.url();
  await page.goBack();
  await expect(page).toHaveURL(listUrl);
  await expect(page.locator(".label-row")).toHaveCount(2);
  await page.goForward();
  await expect(page).toHaveURL(detailUrl);
  await expect(page.locator(".label-row")).toHaveCount(1);
  await search(page, "噁心");
  await expect(page.locator("#status")).toContainText("不查仿單內文");
  await page.goBack();
  await expect(page.locator(".label-row")).toHaveCount(1);
});

test("藥證清單仍分批 50、100、110，不重複且未預抓仿單", async ({ page }) => {
  const requests = [];
  page.on("request", request => { if (request.url().includes("/data/documents/")) requests.push(request.url()); });
  await search(page, "容量測試藥品");
  await selectTab(page);
  await expect(page.locator(".label-row")).toHaveCount(50);
  await page.getByRole("button", { name: "載入更多結果" }).click();
  await expect(page.locator(".label-row")).toHaveCount(100);
  await page.getByRole("button", { name: "載入更多結果" }).click();
  await expect(page.locator(".label-row")).toHaveCount(110);
  await expect(page.locator("#load-more")).toBeHidden();
  const numbers = await page.locator(".label-row").evaluateAll(nodes => nodes.map(node => node.dataset.license));
  expect(new Set(numbers).size).toBe(110);
  await expect(page.locator(".source-note")).toContainText("已顯示 110 張");
  expect(requests).toEqual([]);
});

test("手機章節、品項與長仿單無橫向捲動，無 console error", async ({ page }) => {
  const errors = [];
  page.on("pageerror", error => errors.push(error.message));
  page.on("console", message => { if (message.type() === "error") errors.push(message.text()); });
  await mockRules(page, `${ruleSource}${"長原文abcdefghijklmnopqrstuvxyz".repeat(150)}`);
  for (const width of [320, 360, 390, 500, 680]) {
    await page.setViewportSize({ width, height: 844 });
    await search(page, "TEST INGREDIENT");
    await selectTab(page, "nhi");
    await page.locator(".items summary").click();
    await expect(page.locator(".item-row")).toHaveCount(3);
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
    const dimensions = await page.locator(".rule-text").evaluate(node => ({ client: node.clientHeight, scroll: node.scrollHeight }));
    expect(dimensions.scroll).toBeGreaterThan(dimensions.client);
    await openLabel(page);
    await card(page).locator(".indication-toggle").click();
    await card(page).getByRole("button", { name: "全部展開", exact: true }).click();
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  }
  expect(errors).toEqual([]);
});

test("不可信健保與仿單內容只當文字，官方入口不能被資料改址", async ({ page }) => {
  const hostile = '<img src=x onerror=alert(1)><script>window.attacked=true</script>';
  await mockRules(page, `1.1. 測試\n${hostile}`);
  await page.route("**/data/documents/*.json", async route => {
    const response = await route.fetch();
    const doc = await response.json();
    doc.official_url = "https://evil.example/not-official";
    doc.sections[0].content_text = hostile;
    await route.fulfill({ response, json: doc });
  });
  await page.goto(`/?license=${encodeURIComponent(license)}`);
  await complete(page);
  await openLabel(page);
  await expect(page.locator(".rule-text")).toContainText(hostile);
  await expect(card(page).locator(".original-text").first()).toHaveText(hostile);
  await expect(page.locator("#results img, #results script")).toHaveCount(0);
  await expect(card(page).getByRole("link", { name: "官方仿單入口" })).toHaveAttribute("href", `https://mcp.fda.gov.tw/im_detail_1/${encodeURIComponent(license)}`);
  expect(await page.evaluate(() => window.attacked)).toBeUndefined();
});

test("目錄失敗或非法查詢有明確訊息，不當成功", async ({ page }) => {
  await search(page, "甲");
  await expect(page.locator("#status")).toHaveText("請輸入 2 到 100 個字元。");
  await page.goto(`/?q=${"a".repeat(101)}`);
  await expect(page.locator("#status")).toHaveText("請輸入 2 到 100 個字元。");
  await page.goto("/?license=不存在");
  await expect(page.locator("#status")).toContainText("查無此有效藥證");
  await page.route("**/data/catalog.json", route => route.fulfill({ status: 503, body: "fixture error" }));
  await page.goto(`/?license=${encodeURIComponent(license)}`);
  await expect(page.locator("#status")).toContainText("藥品查詢索引讀取失敗");
  await expect(page.locator(".label-row")).toHaveCount(0);
});

test("仿單下載失敗或藥證不符只顯示錯誤，收合重開可重試", async ({ page }) => {
  await page.route("**/data/documents/*.json", route => route.fulfill({ status: 503, body: "fixture failure" }));
  await page.goto(`/?license=${encodeURIComponent(license)}`);
  await complete(page);
  await selectTab(page);
  await card(page).locator(".label-full > summary").click();
  await expect(card(page).locator(".label-status")).toContainText("仿單內容讀取失敗");
  await expect(card(page).locator(".label-version")).toHaveCount(0);
  await page.unroute("**/data/documents/*.json");
  await page.route("**/data/documents/*.json", async route => {
    const response = await route.fetch();
    const doc = await response.json();
    doc.license_no = "錯誤藥證";
    await route.fulfill({ response, json: doc });
  });
  await card(page).locator(".label-full > summary").click();
  await card(page).locator(".label-full > summary").click();
  await expect(card(page).locator(".label-status")).toContainText("仿單內容與藥證不一致");
  await expect(card(page).locator(".label-version")).toHaveCount(0);
  await page.unroute("**/data/documents/*.json");
  await card(page).locator(".label-full > summary").click();
  await openLabel(page);
  await expect(card(page).locator(".label-version")).toBeVisible();
});

test("健保資料讀取失敗仍保留藥證與可展開仿單，不把缺資料當無限制", async ({ page }) => {
  await page.route("**/data/nhi/rules.json", route => route.fulfill({ status: 503, body: "fixture failure" }));
  await page.goto(`/?license=${encodeURIComponent(license)}`);
  await complete(page);
  await expect(page.locator(".rule-missing")).toContainText("健保條文讀取失敗");
  await openLabel(page);
  await expect(card(page).locator(".label-version")).toBeVisible();
  await page.unroute("**/data/nhi/rules.json");
  await page.route("**/data/nhi/index.json", route => route.fulfill({ status: 503, body: "fixture failure" }));
  await page.reload();
  await complete(page);
  await expect(page.locator("#nhi-update-notice")).toContainText("健保對照資料讀取失敗");
  await expect(page.locator("#status")).toContainText("給付章節 無法確認");
  await openLabel(page);
  await expect(card(page).locator(".label-version")).toBeVisible();
});

test("保留健保舊版失敗警告與首次尚未取得，仍可載入仿單", async ({ page }) => {
  let available = true;
  const ruleRequests = [];
  page.on("request", request => { if (request.url().includes("/data/nhi/rules.json")) ruleRequests.push(request.url()); });
  await page.route("**/data/nhi/index.json", async route => {
    const response = await route.fetch();
    const index = { ...await response.json(), available,
      nhi_rules_status: "failed", nhi_rules_last_error: "fixture：Word 下載失敗", nhi_rules_last_checked_at: "2026-09-16T08:00:00+08:00" };
    if (!available) index.meta = null;
    await route.fulfill({ response, json: index });
  });
  for (available of [true, false]) {
    ruleRequests.length = 0;
    await page.goto(`/?license=${encodeURIComponent(license)}`);
    await complete(page);
    await expect(page.locator("#nhi-update-notice")).toContainText("Word 下載失敗");
    await expect(page.locator("#nhi-update-notice")).toContainText(available
      ? "健保條文最近一次更新失敗，目前顯示 115.7.23 版本（2026-07-23）" : "健保條文尚未取得");
    expect(ruleRequests).toHaveLength(available ? 1 : 0);
    await openLabel(page);
    await expect(card(page).locator(".label-version")).toBeVisible();
  }
});

test("版本、涵蓋與授權保留，過期／缺日期／未來日期仍醒目警告", async ({ page }) => {
  await expect(page.locator("#data-version")).toContainText(/2026-09-15.*114 份.*指紋 [a-f0-9]{12}/u);
  await expect(page.locator("footer")).toContainText("衛生福利部食品藥物管理署");
  await expect(page.locator("footer")).toContainText("衛生福利部中央健康保險署");
  await expect(page.getByRole("link", { name: "政府資料開放授權條款-第1版" })).toBeVisible();
  await expect(page.locator("#freshness-warning")).toBeHidden();
  await page.clock.setFixedTime("2026-10-01T08:00:00+08:00");
  await page.reload();
  await expect(page.locator("#freshness-warning")).toContainText("16 天沒有更新");
  await expect(page.locator("#freshness-warning")).toBeVisible();
  let dataDate;
  await page.route("**/data/manifest.json", async route => {
    const response = await route.fetch();
    const manifest = await response.json();
    manifest.data_retrieved_at = dataDate;
    manifest.built_at = "2026-10-01T00:00:00Z";
    await route.fulfill({ response, json: manifest });
  });
  await page.reload();
  await expect(page.locator("#freshness-warning")).toContainText("無法確認官方資料更新日期");
  dataDate = "2099-01-01T00:00:00Z";
  await page.reload();
  await expect(page.locator("#freshness-warning")).toContainText("日期晚於今天");
});

test("所有外連隔離新分頁，藥證內連結留在 iframe 且支援返回", async ({ page }) => {
  await page.goto(`/?license=${encodeURIComponent(license)}`);
  await complete(page);
  for (const link of await page.locator('a[href^="https://"]').all()) {
    await expect(link).toHaveAttribute("target", "_blank");
    await expect(link).toHaveAttribute("rel", "noopener noreferrer");
  }
  await expect(page.locator("footer a")).toHaveCount(5);
  await expect(page.getByRole("link", { name: "藥品仿單或外盒資料集" })).toHaveAttribute("href", "https://data.gov.tw/dataset/9117");
  await page.goto("/");
  await page.evaluate(() => {
    const frame = document.createElement("iframe");
    frame.title = "OE 仿單側欄";
    frame.src = "/?q=TEST%20INGREDIENT";
    document.body.append(frame);
  });
  const frame = page.frameLocator('iframe[title="OE 仿單側欄"]');
  await expect(frame.locator(".label-row")).toHaveCount(2);
  await frame.getByRole("tab", { name: /^仿單/ }).click();
  await frame.locator(`.label-row[data-license="${license}"] .label-name > a`).click();
  await expect(frame.locator(".label-row")).toHaveCount(1);
  await expect(page).toHaveURL("http://127.0.0.1:4173/");
  const native = page.frames().find(candidate => candidate.parentFrame());
  await native.evaluate(() => history.back());
  await expect(frame.locator(".label-row")).toHaveCount(2);
});

test("正式 smoke 仍驗證 q 與 license、實際展開仿單及手機寬度", async ({ baseURL }) => {
  const report = await verifyDeployment({ url: baseURL, expectedReleaseId: "e2e-fixture",
    expectedAppSha: "a".repeat(40), expectedDataSha: "b".repeat(40), allowLocal: true });
  expect(report.ready).toBe(true);
  expect(report.query_parameters).toEqual(["q", "license"]);
  expect(report.console_errors).toBe(0);
});

test("三分頁原地切換、正確計數、URL 可重載並保留 license 範圍", async ({ page }) => {
  await search(page, "TEST INGREDIENT");
  const tabs = page.getByRole("tablist", { name: "查詢結果類型" });
  await expect(tabs.getByRole("tab")).toHaveCount(3);
  await expect(page.locator("#tab-nhi")).toHaveText("健保給付（1章）");
  await expect(page.locator("#tab-label")).toHaveText("仿單（2張）");
  await expect(page.locator("#tab-nhi")).toHaveAttribute("aria-selected", "true");
  await expect(page.locator("#panel-nhi")).toBeVisible();
  await expect(page.locator("#panel-label")).toBeHidden();
  await page.evaluate(() => { window.tabSentinel = 42; scrollTo(0, 0); });
  await selectTab(page);
  expect(await page.evaluate(() => ({ value: window.tabSentinel, y: scrollY }))).toEqual({ value: 42, y: 0 });
  await expect(page).toHaveURL(url => url.searchParams.get("tab") === "label");
  await expect(page.locator("#panel-nhi")).toBeHidden();
  await expect(page.locator("#panel-label")).toBeVisible();
  await page.reload();
  await complete(page);
  await expect(page.locator("#tab-label")).toHaveAttribute("aria-selected", "true");
  await selectTab(page, "nhi");
  await page.goBack();
  await expect(page.locator("#tab-label")).toHaveAttribute("aria-selected", "true");
  await page.goto(`/?license=${encodeURIComponent(license)}&tab=label`);
  await complete(page);
  await expect(page.locator("#tab-label")).toHaveText("仿單（1張）");
  await expect(page.locator(".label-row")).toHaveCount(1);
  await selectTab(page, "nhi");
  await expect(page.locator(".group")).toHaveCount(1);
  await expect(page.locator("#tab-nhi")).toHaveAttribute("aria-controls", "panel-nhi");
  await expect(page.locator("#panel-nhi")).toHaveAttribute("aria-labelledby", "tab-nhi");
});

test("分頁可用方向鍵與 Home End 操作，只有目前分頁進入 Tab 順序", async ({ page }) => {
  await page.goto(`/?license=${encodeURIComponent(license)}`);
  await complete(page);
  const nhi = page.locator("#tab-nhi");
  const label = page.locator("#tab-label");
  const changes = page.locator("#tab-changes");
  await nhi.focus();
  for (const [key, target, other, value] of [
    ["ArrowRight", label, nhi, "label"], ["ArrowRight", changes, label, "changes"], ["ArrowRight", nhi, changes, "nhi"],
    ["ArrowLeft", changes, nhi, "changes"], ["Home", nhi, changes, "nhi"], ["End", changes, nhi, "changes"],
  ]) {
    await page.keyboard.press(key);
    await expect(target).toBeFocused();
    await expect(target).toHaveAttribute("aria-selected", "true");
    await expect(target).toHaveAttribute("tabindex", "0");
    await expect(other).toHaveAttribute("aria-selected", "false");
    await expect(other).toHaveAttribute("tabindex", "-1");
    await expect(page).toHaveURL(url => url.searchParams.get("tab") === value);
  }
});

test("適應症兩行收合、展開逐字原文、無資料明示，切分頁不重抓仿單", async ({ page }) => {
  const requests = [];
  page.on("request", request => { if (request.url().includes("/data/documents/")) requests.push(request.url()); });
  await search(page, "TEST INGREDIENT");
  await selectTab(page);
  const text = card(page).locator(".indication-text");
  const original = await text.textContent();
  expect(original).toMatch(/^  核准適應症合成測試：/u);
  await expect(text).toHaveCSS("-webkit-line-clamp", "2");
  const collapsed = await text.evaluate(node => ({ height: node.clientHeight, line: parseFloat(getComputedStyle(node).lineHeight) }));
  expect(collapsed.height).toBeLessThanOrEqual(Math.ceil(collapsed.line * 2));
  // 按鈕文字會在「…展開」／「收合」間切換，改以 class 定位同一顆按鈕。
  const toggle = card(page).locator(".indication-toggle");
  await expect(toggle).toHaveText("…展開");
  await toggle.click();
  await expect(toggle).toHaveAttribute("aria-expanded", "true");
  await expect(toggle).toHaveText("收合");
  expect(await text.textContent()).toBe(original);
  expect(await text.evaluate(node => node.clientHeight)).toBeGreaterThan(collapsed.height);
  await toggle.click();
  await expect(toggle).toHaveAttribute("aria-expanded", "false");
  await expect(card(page, secondLicense).locator(".indication-text")).toHaveText("來源未提供");
  await expect(card(page, secondLicense).locator(".indication-toggle")).toHaveCount(0);
  expect(requests).toHaveLength(0);
  await openLabel(page);
  await selectTab(page, "nhi");
  await selectTab(page);
  await expect(card(page).locator(".label-version")).toBeVisible();
  expect(requests).toHaveLength(1);
});

test("容量超限時的適應症只在展開才讀分檔，失敗明示並可重試", async ({ page }) => {
  const source = '  分檔原文\n<img src=x onerror=alert(1)>' + "適應症保留原文。".repeat(40);
  const file = "data/indications/0123456789abcdef0123.json";
  let requests = 0;
  let fail = true;
  await page.route("**/data/catalog.json", async route => {
    const response = await route.fetch();
    const catalog = await response.json();
    const row = catalog.rows.find(row => row[0] === license);
    row[catalog.columns.indexOf("approved_indication")] = "";
    row[catalog.columns.indexOf("indication_preview")] = [...source].slice(0, 80).join("");
    row[catalog.columns.indexOf("indication_path")] = file;
    await route.fulfill({ response, json: catalog });
  });
  await page.route(`**/${file}`, async route => {
    requests += 1;
    if (fail) await route.fulfill({ status: 503, body: "fixture failure" });
    else await route.fulfill({ json: { schema_version: 1, license_no: license, source_field: "適應症", approved_indication: source } });
  });
  await page.goto(`/?license=${encodeURIComponent(license)}&tab=label`);
  await complete(page);
  expect(requests).toBe(0);
  const toggle = card(page).locator(".indication-toggle");
  await toggle.click();
  await expect(card(page).locator(".indication-status")).toContainText("適應症讀取失敗");
  await expect(toggle).toHaveAttribute("aria-expanded", "false");
  fail = false;
  await toggle.click();
  await expect(toggle).toHaveAttribute("aria-expanded", "true");
  expect(await card(page).locator(".indication-text").textContent()).toBe(source);
  await expect(card(page).locator("img, script")).toHaveCount(0);
  await toggle.click();
  await toggle.click();
  expect(requests).toBe(2);
});

test("仿單段落、巢狀清單、表格與格式回退均保留原文", async ({ page }) => {
  const source = "標題 甲 乙 丙 5.4 mg";
  await page.route("**/data/documents/*.json", async route => {
    const response = await route.fetch();
    const doc = await response.json();
    doc.sections[0].content_text = source;
    doc.sections[0].layout = [[0,"h"], [3,"ul"], [3,"li"], [3,"p"], [5,"ul"], [5,"li"], [5,"p"],
      [7,"end"], [7,"end"], [7,"end"], [7,"end"], [7,"table"], [7,"tr"], [7,"th"], [7,"p"],
      [9,"end"], [9,"td",1,3], [9,"p"], [15,"end"], [15,"end"], [15,"end"]];
    doc.sections[1].layout = [[0, "script"], [999, "end"]];
    doc.sections[2].table_unformatted = true;
    await route.fulfill({ response, json: doc });
  });
  await page.setViewportSize({ width: 320, height: 760 });
  await search(page, "TEST INGREDIENT");
  await openLabel(page);
  await card(page).getByText("全部展開", { exact: true }).click();
  const first = card(page).locator(".original-text").first();
  expect(await first.textContent()).toBe(source);
  await expect(first.locator("ul ul li")).toHaveText("乙");
  await expect(first.locator("td")).toHaveAttribute("colspan", "3");
  await expect(first.locator("td")).toHaveText("5.4 mg");
  await expect(card(page).locator("script")).toHaveCount(0);
  await expect(card(page).locator(".layout-warning")).toHaveCount(2);
  await expect(card(page).locator(".original-text").nth(1)).toHaveText("可能發生噁心（Nausea）。");
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
});

test("表格可嵌在清單和儲存格內，子表共用捲動區，項目符號留在原欄", async ({ page }) => {
  await page.route("**/data/documents/*.json", async route => {
    const response = await route.fetch();
    const doc = await response.json();
    doc.sections[0].content_text = "甲乙丙丁";
    doc.sections[0].layout = [
      [0, "ol"], [0, "li"], [0, "p"], [1, "table"], [1, "tr"],
      [1, "th"], [1, "table"], [1, "tr"], [1, "td"], [1, "p"],
      [2, "end"], [2, "end"], [2, "end"], [2, "end"],
      [2, "td"], [2, "li"], [2, "p"], [3, "end"], [3, "end"],
      [3, "end"], [3, "end"], [3, "p"], [4, "end"], [4, "end"],
    ];
    await route.fulfill({ response, json: doc });
  });
  await page.setViewportSize({ width: 320, height: 760 });
  await search(page, "TEST INGREDIENT");
  await openLabel(page);
  await card(page).getByText("全部展開", { exact: true }).click();
  const body = card(page).locator(".original-text").first();
  expect(await body.textContent()).toBe("甲乙丙丁");
  await expect(body.locator(".label-table")).toHaveCount(1);
  await expect(body.locator("ol > li > .label-table > table th table td")).toHaveText("乙");
  await expect(body.locator("td > ul > li")).toHaveText("丙");
  await expect(card(page).locator(".layout-warning")).toHaveCount(0);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
});

test("Enter 連查、中文組字與拼字提示不重載，也不自動展示近似藥品", async ({ page }) => {
  await page.goto("/?q=alpha&tab=label");
  await complete(page);
  const input = page.locator("#query");
  const loads = [];
  page.on("request", request => { if (request.isNavigationRequest()) loads.push(request.url()); });
  await input.fill("乙測試");
  await input.dispatchEvent("keydown", { key: "Enter", isComposing: true });
  await expect(page).toHaveURL(/q=alpha/u);
  await input.press("Enter");
  await expect(card(page, secondLicense)).toBeVisible();
  await input.fill("alpah");
  await input.press("Enter");
  await expect(page.locator(".suggestions button")).toHaveText("alpha");
  await expect(page.locator(".label-row,.group")).toHaveCount(0);
  await page.locator(".suggestions button").click();
  await expect(card(page)).toBeVisible();
  await input.fill("del-ta test");
  await input.press("Enter");
  await expect(card(page, noLabel)).toBeVisible();
  await expect(page.locator(".label-full")).toHaveCount(0);
  await expect(page.locator(".insert-link")).toHaveAttribute("href", 'https://mcp.fda.gov.tw/im_detail_1/' + encodeURIComponent(noLabel));
  await page.goBack();
  await expect(card(page)).toBeVisible();
  expect(loads).toEqual([]);
});

test("限制原生表單的嵌入頁也能用 Enter 和按鈕連續查詢", async ({ page }) => {
  await page.setContent('<iframe sandbox="allow-scripts allow-same-origin" src="/?q=alpha&tab=label"></iframe>');
  const frame = page.frameLocator("iframe");
  const input = frame.locator("#query");
  await expect(frame.locator(".english-name")).toContainText("ALPHA");
  await input.fill("beta");
  await input.press("Enter");
  await expect(frame.locator(".english-name")).toContainText("BETA");
  await input.fill("gamma");
  await frame.locator(".search button").click();
  await expect(frame.locator(".english-name")).toContainText("GAMMA");
});

test("給付異動分頁可單獨瀏覽、按章號比對，兩個日期及前後原文各自呈現", async ({ page }) => {
  await page.goto("/?tab=changes");
  const panel = page.locator("#panel-changes");
  await expect(panel.getByRole("heading", { name: "全部已收錄公告" })).toBeVisible();
  const first = panel.locator(".revision").first();
  const data = await page.request.get("/nhi-revisions.json").then(r => r.json());
  const n = data.notices[0];
  await expect(first.locator("time")).toHaveText([n.posted, n.effective]);
  await expect(first.getByText("官方公告")).toHaveAttribute("href", n.url);
  await expect(first.getByText("修訂對照表 PDF")).toHaveAttribute("href", n.pdf);
  await first.locator("summary").first().click();
  const columns = first.locator(".revision-columns").first();
  await expect(columns.locator("h4")).toHaveText(["修訂前", "修訂後"]);
  expect(await columns.locator("p").allTextContents()).toEqual([n.changes[0].before, n.changes[0].after]);
  await page.route("**/data/nhi/index.json", async route => {
    const response = await route.fetch();
    const index = await response.json();
    for (const rows of Object.values(index.items)) for (const row of rows) row.chapters = [n.changes[0].chapter];
    await route.fulfill({ response, json: index });
  });
  await page.goto("/?q=alpha&tab=changes");
  await expect(panel.locator(".revision-detail .pill").first()).toHaveText("本次查詢章節");
  await selectTab(page, "nhi");
  await page.goBack();
  await expect(panel).toBeVisible();
});

test("已收錄範圍以外的章節可查看全部公告，手機不橫向捲動", async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 800 });
  await page.goto("/?q=alpha&tab=changes");
  const panel = page.locator("#panel-changes");
  await expect(panel).toContainText("已收錄公告中未找到相符章節");
  await panel.getByText("查看全部已收錄公告").click();
  await panel.locator("summary").first().click();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(320);
  await panel.getByText("返回本次查詢").click();
  await expect(panel.locator(".revision")).toHaveCount(0);
});

test("公告來源不符時禁止連出，保留重試及原給付內容", async ({ page }) => {
  await page.route("**/nhi-revisions.json", async route => {
    const response = await route.fetch();
    const json = await response.json();
    json.notices[0].url = "https://www.nhi.gov.tw.evil.invalid/ch/cp-000.html";
    await route.fulfill({ response, json });
  }, { times: 1 });
  await page.goto("/?q=alpha&tab=changes");
  await expect(page.locator("#panel-changes")).toContainText("無法判斷異動");
  await expect(page.locator('a[href*="evil.invalid"]')).toHaveCount(0);
  await page.getByText("重新讀取").click();
  await expect(page.locator("#panel-changes")).toContainText("查看全部已收錄公告");
  await selectTab(page, "nhi");
  await expect(page.locator("#panel-nhi .group")).toBeVisible();
});

test("Word 比對保留雙版原文，沒有公告日期時分欄待核對，查詢可切回全部", async ({ page }) => {
  const changes = [{ chapter: "1.1", kind: "修改" }, { chapter: "9.2", kind: "新增" }];
  const entries = ["2026-07-01", "2026-07-23"].map((version, i) => ({
    version, changes: i ? changes : [], docx_sha256: "a".repeat(64), text_sha256: "b".repeat(64),
  }));
  await page.route("**/data/nhi/word-history.json", route => route.fulfill({ json: entries }));
  await page.route("**/data/nhi/versions/2026-07-23.json", route => route.fulfill({ json: {
    previous: entries[0].version, version: entries[1].version,
    pairs: changes.map((c, i) => ({ ...c, before: i ? "" : "舊條文", after: "新條文", highlights: [[], [[0, 3]]] })),
  }}));
  await page.goto("/?q=alpha&tab=changes");
  const history = page.locator(".word-history");
  await expect(history.locator(".word-dates span")).toHaveText(["公告日　待核對", "生效日　待核對"]);
  await expect(history.locator("details")).toHaveCount(1);
  await history.locator("summary").click();
  await expect(history.locator(".revision-columns p")).toHaveText(["舊條文", "新條文"]);
  await expect(history.locator("mark")).toHaveText("新條文");
  await history.getByText("查看該版全部差異").click();
  await expect(history.locator("details")).toHaveCount(2);
  await history.locator("select").selectOption("2026-07-01");
  await expect(history).toContainText("首次留存");
  await expect(history.locator("details")).toHaveCount(0);
  await expect(history.locator("a[download]")).toHaveAttribute("href", "./data/nhi/versions/2026-07-01.txt");
});

test("Word 歷史檔錯誤不影響官方公告", async ({ page }) => {
  await page.route("**/data/nhi/word-history.json", route => route.fulfill({ json: [{ version: "bad" }] }));
  await page.goto("/?tab=changes");
  await expect(page.locator(".word-history")).toContainText("無法確認異動");
  await expect(page.locator("#panel-changes article").first()).toBeVisible();
});
