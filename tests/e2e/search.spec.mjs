import { readFile } from "node:fs/promises";
import { expect as baseExpect, test } from "@playwright/test";
import { verifyDeployment } from "../../scripts/verify-deployed.mjs";

// Local traces include ~19s page creation and ~10s catalog + label loads.
// Keep bounded retries, with room for browser setup inside the test budget.
test.setTimeout(90_000);
const expect = baseExpect.configure({ timeout: 15_000 });

const license = "測試藥證字第000001號";
const noLabel = "測試藥證字第000004號";
async function search(page, q) {
  if (!(await page.locator("#query").isVisible())) {
    await page.locator("#search-panel > summary").click();
  }
  await page.locator("#query").fill(q);
  await page.getByRole("button", { name: "查詢", exact: true }).click();
  await expect(page).toHaveURL(url => url.searchParams.get("q") === q && !url.searchParams.has("license"));
  await expect(page.locator("#status")).toHaveText(/^(?:找到 \d+ 張藥證，已顯示 \d+ 張。|已開啟仿單：.+|查無符合的藥證。.*|請輸入 2 到 100 個字元。)$/u);
}

test.beforeEach(async ({ page, context }) => {
  await context.route(/^https?:\/\//u, async route => {
    const url = new URL(route.request().url());
    if (url.origin !== "http://127.0.0.1:4173") throw new Error(`離線測試禁止外部請求：${url.origin}`);
    await route.fallback();
  });
  await page.clock.setFixedTime("2026-09-16T08:00:00+08:00");
  await page.goto("/");
  // The initial HTML is visible before the module installs submit handlers.
  await expect(page.locator("#status")).toHaveText("請輸入至少 2 個字元的藥名、成分或代碼。");
});

test("一個查詢框，清單包含基本資料與涵蓋標籤，內文不參與查詢", async ({ page }) => {
  await expect(page.locator("input")).toHaveCount(1);
  await search(page, "測試");
  await expect(page.locator("#results article")).toHaveCount(50);
  await expect(page.locator("#status")).toContainText("114 張藥證");
  await search(page, "TEST INGREDIENT");
  await expect(page.locator("#results article")).toHaveCount(2);
  const first = page.locator("#results article").first();
  await expect(first).toContainText("甲測試錠");
  await expect(first).toContainText("ALPHA TEST TABLETS");
  await expect(first).toContainText(license);
  await expect(first).toContainText("成分：TEST INGREDIENT");
  await expect(first).toContainText("健保碼：A000000001");
  await expect(first).toContainText("ATC：A01AA01");
  await expect(first.locator(".badge")).toHaveText("有結構化仿單");
  await search(page, "噁心");
  await expect(page.locator("#results article")).toHaveCount(0);
  await expect(page.locator("#status")).toContainText("不查仿單內文");
});

test("q 單筆自動開仿單，藥名、代碼、全形及大小寫皆可查", async ({ page }) => {
  for (const q of [license, "甲測試錠", "ａｌｐｈａ ｔｅｓｔ", "a000000001", "ａ０１ａａ０１"]) {
    await page.goto(`/?q=${encodeURIComponent(q)}`);
    await expect(page.locator("#status")).toHaveText(`已開啟仿單：${license}`);
    await expect(page.locator("#query")).toHaveValue(q);
    await expect(page.locator("#results article")).toHaveCount(1);
    await expect(page.locator(".label-section")).toHaveCount(3);
  }
});

test("license 深連結有目錄、各章原文、版本日期及兩個指定外連", async ({ page }) => {
  await page.goto(`/?license=${encodeURIComponent(license)}`);
  await expect(page.locator(".label-version")).toHaveText("仿單版本：1｜仿單日期：2026-09-01");
  await page.getByRole("link", { name: "全部章節", exact: true }).click();
  const toc = page.getByRole("navigation", { name: "仿單章節目錄" });
  await expect(toc.locator("a")).toHaveCount(3);
  await expect(page.locator(".original-text").nth(0)).toHaveText("懷孕期間使用前應諮詢醫療人員。");
  await expect(page.locator(".original-text").nth(1)).toHaveText("可能發生噁心（Nausea）。");
  await expect(page.locator(".original-text").nth(2)).toHaveText("腎功能不全者應調整劑量。");
  await expect(page.getByRole("link", { name: "食藥署仿單頁", exact: true }))
    .toHaveAttribute("href", `https://mcp.fda.gov.tw/im_detail_1/${encodeURIComponent(license)}`);
  await expect(page.getByRole("link", { name: "健保給付", exact: true }))
    .toHaveAttribute("href", "#nhi-rules");
  await toc.locator("a").nth(1).click();
  await expect(page.locator("#section-2")).toHaveAttribute("open", "");
  await expect(page).toHaveURL(/#section-2$/u);
  await page.reload();
  await expect(page.locator("#section-2")).toBeInViewport();
});

test("清單、仿單與其他查詢之間可用瀏覽器上一頁及下一頁", async ({ page }) => {
  await search(page, "TEST INGREDIENT");
  const listUrl = page.url();
  await page.getByRole("link", { name: "甲測試錠", exact: true }).click();
  await expect(page.locator(".label-version")).toBeVisible();
  await expect(page).toHaveURL(/license=/u);
  const labelUrl = page.url();
  await page.goBack();
  await expect(page).toHaveURL(listUrl);
  await expect(page.locator("#results article")).toHaveCount(2);
  await page.goForward();
  await expect(page).toHaveURL(labelUrl);
  await expect(page.locator(".label-version")).toBeVisible();
  await search(page, "噁心");
  await page.goBack();
  await expect(page.locator(".label-version")).toBeVisible();
});

test("沒有結構化仿單仍顯示健保區塊，不請求仿單內容檔", async ({ page }) => {
  const requests = [];
  page.on("request", request => requests.push(request.url()));
  for (const width of [1280, 360]) {
    await page.setViewportSize({ width, height: 844 });
    await page.goto(`/?license=${encodeURIComponent(noLabel)}`);
    await expect(page.locator("#status")).toHaveText("尚無結構化仿單，請至食藥署確認；不保證該頁有仿單。");
    await expect(page.locator(".badge")).toHaveText("尚無結構化仿單（連食藥署）");
    await expect(page.locator("#results article")).toContainText("丁測試口服液");
    await expect(page.locator("#results .resource-links a")).toHaveCount(2);
    await expect(page.locator(".label-section")).toHaveCount(0);
    if (width === 1280) await expect(page.locator("#query")).toBeVisible();
    else await expect(page.locator("#query")).toBeHidden();
  }
  expect(requests.some(url => url.includes("data/documents/"))).toBe(false);
});

test("清單分批顯示且不重複藥證", async ({ page }) => {
  for (const width of [1280, 360]) {
    await page.setViewportSize({ width, height: 844 });
    await search(page, "容量測試藥品");
    await expect(page.locator("#query")).toBeVisible();
    await expect(page.locator("#results article")).toHaveCount(50);
    await page.getByRole("button", { name: "載入更多結果" }).click();
    await expect(page.locator("#results article")).toHaveCount(100);
    await page.getByRole("button", { name: "載入更多結果" }).click();
    await expect(page.locator("#results article")).toHaveCount(110);
    await expect(page.locator("#load-more")).toBeHidden();
    const licenses = await page.locator(".license-number").allTextContents();
    expect(new Set(licenses).size).toBe(110);
    await expect(page.locator("#status")).toHaveText("找到 110 張藥證，已顯示 110 張。");
  }
});

test("手機清單和長仿單無橫向捲動且無 console error", async ({ page }) => {
  const errors = [];
  page.on("pageerror", error => errors.push(error.message));
  page.on("console", message => { if (message.type() === "error") errors.push(message.text()); });
  for (const width of [320, 360, 390, 500]) {
    await page.setViewportSize({ width, height: 844 });
    await search(page, "測試");
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
    await page.goto(`/?license=${encodeURIComponent("容量測試字第000042號")}`);
    await expect(page.locator(".label-section")).toHaveCount(50);
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  }
  expect(errors).toEqual([]);
});

test("資料版本、涵蓋率與授權出處可見", async ({ page }) => {
  await expect(page.locator("#freshness-warning")).toBeHidden();
  await expect(page.locator("#data-version")).toContainText(/2026-09-15.*114 份.*指紋 [a-f0-9]{12}/u);
  await expect(page.locator("#coverage-summary")).toContainText("已有結構化仿單 113／有效藥證 114");
  await expect(page.locator("footer")).toContainText("衛生福利部食品藥物管理署");
  await expect(page.locator("footer")).toContainText("衛生福利部中央健康保險署");
  await expect(page.getByRole("link", { name: "政府資料開放授權條款-第1版" })).toBeVisible();
});

test("超過十四天、缺少日期與未來日期會警告，不拿建置時間冒充", async ({ page }) => {
  await page.clock.setFixedTime("2026-10-01T08:00:00+08:00");
  await page.reload();
  await expect(page.locator("#freshness-warning")).toContainText("16 天沒有更新");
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

test("非法查詢和不存在藥證有清楚訊息", async ({ page }) => {
  await search(page, "甲");
  await expect(page.locator("#status")).toHaveText("請輸入 2 到 100 個字元。");
  await page.goto(`/?q=${"a".repeat(101)}`);
  await expect(page.locator("#status")).toHaveText("請輸入 2 到 100 個字元。");
  await page.goto("/?license=不存在");
  await expect(page.locator("#status")).toContainText("查無此有效藥證");
});

test("不可信原文只顯示文字，來源網址由藥證產生", async ({ page }) => {
  await page.route("**/data/documents/*.json", async route => {
    const response = await route.fetch();
    const doc = await response.json();
    doc.official_url = "javascript:alert(1)";
    doc.pdf_urls = ["https://example.com/file.pdf"];
    doc.sections[0].title = '<img src=x onerror="alert(1)">';
    doc.sections[0].path = [];
    doc.sections[0].content_text = '<script>alert(1)</script><img src=x onerror="alert(1)">';
    await route.fulfill({ response, json: doc });
  });
  await page.goto(`/?license=${encodeURIComponent(license)}`);
  await expect(page.locator(".original-text").first()).toContainText("<script>alert(1)</script>");
  await expect(page.locator("#results img, #results script")).toHaveCount(0);
  await expect(page.getByRole("link", { name: "食藥署仿單頁", exact: true }))
    .toHaveAttribute("href", `https://mcp.fda.gov.tw/im_detail_1/${encodeURIComponent(license)}`);
});

test("仿單載入失敗或藥證不符不會冒充成功", async ({ page }) => {
  let wrongLicense = false;
  await page.route("**/data/documents/*.json", async route => {
    if (!wrongLicense) return route.fulfill({ status: 503, body: "unavailable" });
    const response = await route.fetch();
    const doc = await response.json();
    doc.license_no = noLabel;
    await route.fulfill({ response, json: doc });
  });
  await page.goto(`/?license=${encodeURIComponent(license)}`);
  await expect(page.locator("#status")).toContainText("仿單內容讀取失敗");
  await expect(page.locator(".label-section")).toHaveCount(0);
  wrongLicense = true;
  await page.reload();
  await expect(page.locator("#status")).toContainText("仿單內容與藥證不一致");
});

test("發布 smoke 實際核對 q 與 license 兩個入口", async () => {
  const report = await verifyDeployment({ url: "http://127.0.0.1:4173/", allowLocal: true,
    expectedReleaseId: "e2e-fixture", expectedAppSha: "a".repeat(40), expectedDataSha: "b".repeat(40) });
  expect(report.ready).toBe(true);
  expect(report.query_parameters).toEqual(["q", "license"]);
  expect(report.console_errors).toBe(0);
});

// Synthetic reader content only: no additional official requests or fixture changes.
const referenceText = "…Herceptin IV與Herceptin SC相互轉換給藥的治療[見副作用/不良反應(8)]。 為了預防給藥錯誤… 建議起始劑量為4毫克/公斤，調整至4.5 mg或2.1倍。";
const numberedText = `原文前言。2.1 轉移性乳癌\n保留原文與劑量 2.5 mg。(1) 第一項。 （1）第二項。1. 第三項。一、第四項。5.1 注意事項\n請依原文閱讀。\n\n最後一段。\n${referenceText}`;
const readerSections = [
  ["1", "適應症"], ["2", "用法及用量"], ["3", "禁忌"],
  ["5", "警語及注意事項"], ["6", "特殊族群"],
  ["6.1", "腎功能不全"], ["6.2", "肝功能不全"], ["7", "交互作用"],
].map(([number, title], i) => ({ number, title, path: [],
  content_text: i === 1 ? numberedText : `第${i}章原文。${"這是原文段落，用來驗證閱讀及章節跳轉位置。".repeat(35)}` }));

async function mockReader(page) {
  await page.route("**/data/documents/*.json", async route => {
    const response = await route.fetch();
    const doc = await response.json();
    doc.sections = readerSections;
    await route.fulfill({ response, json: doc });
  });
  await page.goto(`/?license=${encodeURIComponent(license)}`);
  await expect(page.locator(".label-section")).toHaveCount(readerSections.length);
}

test("560px 以下仿單標題位於前 300px，免責全文留在 DOM 且可用鍵盤展開", async ({ page }) => {
  await mockReader(page);
  for (const width of [320, 360, 500, 560]) {
    await page.setViewportSize({ width, height: 844 });
    await page.goto(`/?license=${encodeURIComponent(license)}`);
    await expect(page.locator(".quick-chapters")).toBeVisible();
    const heading = await page.locator(".label-reader-header .drug-name").boundingBox();
    expect(heading.y).toBeGreaterThanOrEqual(0);
    expect(heading.y + heading.height).toBeLessThanOrEqual(300);
    await expect(page.locator(".quick-chapters")).toBeInViewport();
    await expect(page.locator("main > header .subtitle")).toBeHidden();
    await expect(page.locator("#query")).toBeHidden();
    expect(await page.locator(".notice").evaluate(node => node.open)).toBe(false);
    await expect(page.locator(".notice > div")).toHaveText("本網站不是食藥署官方網站。搜尋命中不代表因果、適用、禁用、藥品可互換或符合健保給付；請勿輸入病人資料。");
    const coverage = await page.locator(".coverage-compact").evaluate(node => ({
      height: node.getBoundingClientRect().height, lineHeight: parseFloat(getComputedStyle(node).lineHeight),
      fits: node.scrollWidth <= node.clientWidth,
    }));
    expect(coverage.height).toBeCloseTo(coverage.lineHeight, 0);
    expect(coverage.fits).toBe(true);
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  }
  const noticeSummary = page.locator(".notice > summary");
  await noticeSummary.focus();
  await page.keyboard.press("Enter");
  await expect(page.locator(".notice > div")).toBeVisible();
  await page.keyboard.press("Space");
  await expect(page.locator(".notice > div")).toBeHidden();
  await page.locator("#search-panel > summary").focus();
  await page.keyboard.press("Enter");
  await expect(page.locator("#query")).toBeVisible();
  await search(page, "TEST INGREDIENT");
  await expect(page.locator("#results article")).toHaveCount(2);
  await expect(page.locator("#query")).toBeVisible();
  await page.goBack();
  await expect(page.locator(".quick-chapters")).toBeVisible();
  await expect(page.locator("#query")).toBeHidden();
  await page.setViewportSize({ width: 1280, height: 844 });
  await expect(page.locator("main > header .subtitle")).toBeVisible();
  await expect(page.locator(".notice > div")).toBeVisible();
  await expect(page.locator("#query")).toBeVisible();
  await expect(page.locator(".notice > summary")).toBeHidden();
  await expect(page.locator("#search-panel > summary")).toBeHidden();
  await expect(page.locator(".coverage-full")).toBeVisible();
});

test("常用章節跳轉會展開、避開黏住的頁首，全部章節可開目錄", async ({ page }) => {
  await mockReader(page);
  const chips = page.getByRole("navigation", { name: "常用章節" });
  await expect(chips.getByRole("link")).toHaveText(["適應症", "用法用量", "禁忌", "警語", "特殊族群", "交互作用", "全部章節"]);
  await expect(page.locator(".label-section[open]")).toHaveCount(1);
  await expect(page.locator("#section-2")).toHaveAttribute("open", "");
  for (const width of [1280, 360, 500]) {
    await page.setViewportSize({ width, height: 844 });
    await chips.getByRole("link", { name: "警語", exact: true }).click();
    await expect(page.locator("#section-4")).toHaveAttribute("open", "");
    await expect(page).toHaveURL(/#section-4$/u);
    const position = await page.evaluate(() => ({
      target: document.querySelector("#section-4").getBoundingClientRect().top,
      header: document.querySelector(".label-reader-header").getBoundingClientRect().bottom,
    }));
    expect(position.target).toBeGreaterThanOrEqual(position.header);
    expect(position.target - position.header).toBeLessThan(40);
    await page.locator("#section-4").evaluate(node => { node.open = false; });
  }
  await chips.getByRole("link", { name: "特殊族群", exact: true }).click();
  for (const id of [5, 6, 7]) await expect(page.locator(`#section-${id}`)).toHaveAttribute("open", "");
  await page.evaluate(() => window.scrollBy(0, 180));
  expect(await page.locator(".label-reader-header").evaluate(node => node.getBoundingClientRect().top)).toBeCloseTo(0, 0);
  await expect(chips).toBeInViewport();
  await chips.getByRole("link", { name: "全部章節", exact: true }).click();
  await expect(page.locator(".label-toc")).toHaveAttribute("open", "");
  await expect(page.getByRole("navigation", { name: "仿單章節目錄" }).getByRole("link")).toHaveCount(8);
});

test("全部展開收合與原生 summary 鍵盤操作；收合的原文保留在 DOM", async ({ page }) => {
  await mockReader(page);
  await page.getByRole("button", { name: "全部展開", exact: true }).click();
  await expect(page.locator(".label-section[open]")).toHaveCount(8);
  await page.getByRole("button", { name: "全部收合", exact: true }).click();
  await expect(page.locator(".label-section[open]")).toHaveCount(0);
  const summary = page.locator("#section-3 > summary");
  await summary.focus();
  await page.keyboard.press("Enter");
  await expect(page.locator("#section-3")).toHaveAttribute("open", "");
  await page.keyboard.press("Space");
  await expect(page.locator(".label-section[open]")).toHaveCount(0);
  expect(await page.locator(".label-section").evaluateAll(nodes => nodes.every(node =>
    node.tagName === "DETAILS" && node.firstElementChild.tagName === "SUMMARY"
      && !node.querySelector(".original-text").hasAttribute("hidden")
      && !node.querySelector("[aria-hidden=true], [inert]")))).toBe(true);
  await expect(page.locator("#section-6 .original-text")).toHaveText(readerSections[5].content_text);
});

test("編號分段後可見原文的空白正規化與來源一致，DOM 更逐字相同", async ({ page }) => {
  await mockReader(page);
  const content = page.locator("#section-2 .original-text");
  expect(await content.textContent()).toBe(numberedText);
  expect((await content.innerText()).replace(/\s/gu, "")).toBe(numberedText.replace(/\s/gu, ""));
  await expect(content.locator("h4")).toHaveText(["2.1 轉移性乳癌", "5.1 注意事項"]);
  await expect(content.locator(".numbered-item strong")).toHaveText(["(1)", "（1）", "1.", "一、"]);
  await expect(content.locator("p").filter({ hasText: "[見副作用/不良反應(8)]" })).toHaveText(referenceText);
  await page.getByRole("button", { name: "全部展開", exact: true }).click();
  for (let i = 0; i < readerSections.length; i++) {
    expect(await page.locator(".original-text").nth(i).textContent()).toBe(readerSections[i].content_text);
  }
});

test("360px 的明暗模式可讀、沒有橫捲；一般頁內文不超過 38em", async ({ page }) => {
  await mockReader(page);
  await page.getByRole("button", { name: "全部展開", exact: true }).click();
  for (const colorScheme of ["light", "dark"]) {
    await page.emulateMedia({ colorScheme });
    for (const width of [360, 500, 1280]) {
      await page.setViewportSize({ width, height: 844 });
      const reading = await page.locator("#section-2 .original-text").evaluate(node => {
        const style = getComputedStyle(node);
        const background = getComputedStyle(node.closest("article")).backgroundColor;
        function luminance(rgb) {
          const [r, g, b] = rgb.match(/\d+/gu).slice(0, 3).map(v => {
            const n = Number(v) / 255;
            return n <= 0.04045 ? n / 12.92 : ((n + 0.055) / 1.055) ** 2.4;
          });
          return r * 0.2126 + g * 0.7152 + b * 0.0722;
        }
        const fg = luminance(style.color), bg = luminance(background);
        return { size: parseFloat(style.fontSize), lineHeight: parseFloat(style.lineHeight),
          width: node.getBoundingClientRect().width, contrast: (Math.max(fg, bg) + 0.05) / (Math.min(fg, bg) + 0.05),
          overflow: document.documentElement.scrollWidth > innerWidth };
      });
      expect(reading.size).toBeGreaterThanOrEqual(16);
      expect(reading.size).toBeLessThanOrEqual(17);
      expect(reading.lineHeight / reading.size).toBeCloseTo(1.8);
      expect(reading.width).toBeLessThanOrEqual(38 * reading.size);
      expect(reading.contrast).toBeGreaterThanOrEqual(4.5);
      expect(reading.overflow).toBe(false);
    }
  }
});

test("所有外連有新分頁與隔離屬性；清單內連結留在 iframe，上一頁可返回", async ({ page }) => {
  for (const width of [1280, 360]) {
    await page.setViewportSize({ width, height: 844 });
    await page.goto(`/?license=${encodeURIComponent(license)}`);
    await expect(page.locator("#status")).toHaveText(`已開啟仿單：${license}`);
    const external = page.locator('a[href^="https://"]');
    await expect(external).toHaveCount(6);
    await expect(page.locator("footer a")).toHaveCount(4);
    await expect(page.locator(".resource-links a")).toHaveCount(2);
    for (const link of await external.all()) {
      await expect(link).toHaveAttribute("target", "_blank");
      await expect(link).toHaveAttribute("rel", "noopener noreferrer");
    }
  }
  await page.setViewportSize({ width: 1280, height: 844 });
  await page.goto("/");
  await page.evaluate(() => {
    const frame = document.createElement("iframe");
    frame.title = "OE 仿單側欄";
    frame.src = "/?q=TEST%20INGREDIENT";
    frame.width = "360";
    frame.height = "760";
    document.body.prepend(frame);
  });
  const panel = page.frameLocator('iframe[title="OE 仿單側欄"]');
  await expect(panel.locator("#results article")).toHaveCount(2);
  const link = panel.getByRole("link", { name: "甲測試錠", exact: true });
  await expect(link).not.toHaveAttribute("target");
  await link.click();
  await expect(panel.locator(".label-version")).toBeVisible();
  expect(page.url()).toBe("http://127.0.0.1:4173/");
  expect(await panel.locator("body").evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  // Browser history is shared with the child frame; this is the Back button action.
  await page.evaluate(() => history.back());
  await expect(panel.locator("#results article")).toHaveCount(2);
});


test("同一藥證顯示健保條文和仿單，多碼去重、版本、手機無橫捲", async ({ page }) => {
  const errors = [];
  page.on("pageerror", error => errors.push(error.message));
  page.on("console", message => { if (message.type() === "error") errors.push(message.text()); });
  for (const width of [1280, 320, 360, 390]) {
    await page.setViewportSize({ width, height: 844 });
    const nhiRequests = [];
    const onRequest = request => { if (request.url().includes("/data/nhi/")) nhiRequests.push(request.url()); };
    page.on("request", onRequest);
    await page.goto(`/?license=${encodeURIComponent(license)}`);
    await expect(page.locator("#status")).toHaveText(`已開啟仿單：${license}`);
    await expect(page.getByRole("region", { name: "健保給付規定", exact: true })).toBeVisible();
    await expect(page.getByRole("region", { name: "仿單", exact: true })).toBeVisible();
    await expect(page.locator(".nhi-panel")).toContainText("A000000001");
    await expect(page.locator(".nhi-panel")).toContainText("A000000002");
    await expect(page.locator(".nhi-chapter")).toHaveCount(1);
    await expect(page.locator(".nhi-original-text")).toHaveText("1.1. 測試藥品給付規定（合成測試，非醫療資料）\n限符合官方條文所列條件者使用。\n1.1.1 子章節\n保留子章節及標點「原文」。");
    await expect(page.locator(".nhi-version")).toContainText("2026-07-23");
    await expect(page.locator(".nhi-disclaimer")).toContainText("不代表符合健保給付");
    await expect(page.getByRole("link", { name: "健保署官方給付規定" }))
      .toHaveAttribute("href", "https://www.nhi.gov.tw/ch/np-2508-1.html");
    await expect(page.locator(".label-version")).toBeVisible();
    expect(nhiRequests).toHaveLength(2);
    page.off("request", onRequest);
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
    const bounds = await page.locator(".drug-panels > section").evaluateAll(nodes => nodes.map(node => {
      const rect = node.getBoundingClientRect();
      return { x: rect.x, y: rect.y, right: rect.right, bottom: rect.bottom };
    }));
    if (width > 800) { expect(bounds[0].right).toBeLessThan(bounds[1].x); expect(bounds[0].y).toBe(bounds[1].y); }
    else expect(bounds[1].y).toBeGreaterThan(bounds[0].bottom);
  }
  await page.goto(`/?license=${encodeURIComponent(noLabel)}`);
  await expect(page.locator(".nhi-original-text")).toBeVisible();
  await expect(page.locator(".nhi-panel")).toContainText("A000000005：健保品項檔未列給付規定章節");
  await expect(page.locator(".label-panel")).toContainText("尚無結構化仿單");
  expect(errors).toEqual([]);
});

test("健保條文失敗仍保留仿單並明示錯誤，不把失敗當無章節", async ({ page }) => {
  await page.route("**/data/nhi/rules.json", route => route.fulfill({ status: 503, body: "fixture failure" }));
  await page.goto(`/?license=${encodeURIComponent(license)}`);
  await expect(page.locator(".label-version")).toBeVisible();
  await expect(page.locator(".nhi-error")).toContainText("健保條文讀取失敗");
  await expect(page.locator(".nhi-chapter")).toHaveCount(0);
  await expect(page.locator(".nhi-panel")).not.toContainText("健保品項檔未列給付規定章節");
});


test("健保條件逐項勾選、原句標示與章節標籤，重整清除且手機無橫捲", async ({ page }) => {
  const source = await readFile(new URL("../fixtures/nhi/checklist.txt", import.meta.url), "utf8");
  const errors = [];
  page.on("pageerror", error => errors.push(error.message));
  page.on("console", message => { if (message.type() === "error") errors.push(message.text()); });
  await page.addInitScript(() => {
    window.storageAccesses = [];
    for (const name of ["localStorage", "sessionStorage", "indexedDB"]) {
      Object.defineProperty(window, name, { get() {
        window.storageAccesses.push(name);
        throw new Error(`Checklist must not access ${name}`);
      } });
    }
  });
  await page.route("**/data/nhi/rules.json", async route => {
    const response = await route.fetch();
    const rules = await response.json();
    rules.chapters["1.1"].text = source;
    await route.fulfill({ response, json: rules });
  });
  for (const width of [1280, 320, 360, 390]) {
    await page.setViewportSize({ width, height: 844 });
    await page.goto(`/?license=${encodeURIComponent(license)}`);
    const chapter = page.locator(".nhi-chapter");
    await expect(chapter.locator(".nhi-prior-review-tag")).toHaveText("需事前審查");
    await expect(chapter.locator(".nhi-prior-review-sentence")).toHaveCount(3);
    await expect(chapter.locator(".nhi-prior-review-sentence").first()).toHaveText("本章須事前審查。");
    await expect(chapter.locator("mark")).toHaveCount(3);
    await expect(chapter.locator("mark").nth(1)).toContainText("須事前審核");
    await expect(page.locator(".nhi-checklist-note")).toHaveText("勾選僅供核對、不儲存、不代表符合給付");
    await expect(chapter.getByRole("checkbox")).toHaveCount(5);
    expect(await chapter.locator(".nhi-original-text").textContent()).toBe(source);
    const checkboxes = chapter.getByRole("checkbox");
    await expect(checkboxes.first()).not.toBeChecked();
    await checkboxes.first().check();
    await expect(checkboxes.first()).toBeChecked();
    // Clicking original text also toggles its associated checkbox.
    await chapter.locator(".nhi-checklist-item").nth(1).locator(".nhi-item-text").click();
    await expect(checkboxes.nth(1)).toBeChecked();
    expect(await page.evaluate(() => window.storageAccesses)).toEqual([]);
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
    await page.reload();
    await expect(chapter.getByRole("checkbox")).toHaveCount(5);
    await expect(chapter.locator('input:checked')).toHaveCount(0);
    expect(await chapter.locator(".nhi-original-text").textContent()).toBe(source);
    expect(await page.evaluate(() => window.storageAccesses)).toEqual([]);
  }
  expect(errors).toEqual([]);
});

test("未編號健保條文完整呈現，事前審核仍標原句，不強拆清單", async ({ page }) => {
  const source = "1.1 測試章節\n須事前審核。保留 1.1 與第3.2節，以及 4.5 mg。";
  await page.route("**/data/nhi/rules.json", async route => {
    const response = await route.fetch();
    const rules = await response.json();
    rules.chapters["1.1"].text = source;
    await route.fulfill({ response, json: rules });
  });
  await page.goto(`/?license=${encodeURIComponent(license)}`);
  const chapter = page.locator(".nhi-chapter");
  await expect(chapter.locator(".nhi-prior-review-tag")).toHaveText("需事前審查");
  await expect(chapter.getByRole("checkbox")).toHaveCount(0);
  expect(await chapter.locator(".nhi-original-text").textContent()).toBe(source);
  await expect(chapter.locator("mark")).toHaveText("須事前審核。");
});

test("健保最近更新失敗時顯示舊版警告，首次失敗顯示尚未取得，仿單正常", async ({ page }) => {
  const failure = JSON.parse(await readFile(new URL("../fixtures/nhi/failed-status.json", import.meta.url), "utf8"));
  let hasPrevious = true;
  const ruleRequests = [];
  const errors = [];
  page.on("request", request => { if (request.url().includes("/data/nhi/rules.json")) ruleRequests.push(request.url()); });
  page.on("pageerror", error => errors.push(error.message));
  page.on("console", message => { if (message.type() === "error") errors.push(message.text()); });
  await page.route("**/data/nhi/index.json", async route => {
    const response = await route.fetch();
    const index = { ...await response.json(), ...failure };
    index.available = hasPrevious;
    if (!hasPrevious) index.meta = null;
    await route.fulfill({ response, json: index });
  });
  for (const width of [1280, 320, 360]) {
    await page.setViewportSize({ width, height: 844 });
    for (hasPrevious of [true, false]) {
      ruleRequests.length = 0;
      await page.goto(`/?license=${encodeURIComponent(license)}`);
      await expect(page.locator("#status")).toHaveText(`已開啟仿單：${license}`);
      await expect(page.locator(".label-version")).toBeVisible();
      const warning = page.locator(".nhi-update-warning");
      await expect(warning).toContainText("fixture：健保 Word 下載失敗");
      await expect(warning).toContainText(failure.nhi_rules_last_checked_at);
      if (hasPrevious) {
        await expect(warning).toContainText("健保條文最近一次更新失敗，目前顯示 115.7.23 版本（2026-07-23）");
        await expect(page.locator(".nhi-original-text")).toContainText("限符合官方條文所列條件者使用。");
        expect(ruleRequests).toHaveLength(1);
      } else {
        await expect(warning).toContainText("健保條文尚未取得");
        await expect(page.locator(".nhi-chapter")).toHaveCount(0);
        expect(ruleRequests).toHaveLength(0);
      }
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
    }
  }
  expect(errors).toEqual([]);
});

test("桌機頁首精簡，網站名稱一致，過期警告與搜尋結果留在首屏", async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 800 });
  await page.clock.setFixedTime("2026-10-01T08:00:00+08:00");
  await page.goto("/?q=TEST%20INGREDIENT");
  await expect(page).toHaveTitle("藥品仿單與健保給付查詢");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("藥品仿單與健保給付查詢");
  await expect(page.getByRole("button", { name: "查詢", exact: true })).toBeInViewport();
  await expect(page.locator("#freshness-warning")).toBeVisible();
  await expect(page.locator("#freshness-warning")).toContainText("16 天沒有更新");
  await expect(page.locator("#freshness-warning")).toBeInViewport();
  await expect(page.locator(".notice > div")).toBeVisible();
  await expect(page.locator(".coverage-full")).toBeVisible();
  await expect(page.locator("#results article")).toHaveCount(2);
  await expect(page.locator("#results .drug-name").first()).toBeInViewport();
  const firstResult = await page.locator("#results .drug-name").first().boundingBox();
  expect(firstResult.y + firstResult.height).toBeLessThanOrEqual(640);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
});
