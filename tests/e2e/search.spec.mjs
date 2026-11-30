import { expect, test } from "@playwright/test";
import { verifyDeployment } from "../../scripts/verify-deployed.mjs";

const license = "測試藥證字第000001號";
const noLabel = "測試藥證字第000004號";
async function search(page, q) {
  await page.locator("#query").fill(q);
  await page.getByRole("button", { name: "查詢仿單" }).click();
  await expect(page.locator("#status")).not.toHaveText(/查詢中|讀取中/u);
}

test.beforeEach(async ({ page, context }) => {
  await context.route(/^https?:\/\//u, async route => {
    const url = new URL(route.request().url());
    if (url.origin !== "http://127.0.0.1:4173") throw new Error(`離線測試禁止外部請求：${url.origin}`);
    await route.fallback();
  });
  await page.clock.setFixedTime("2026-09-16T08:00:00+08:00");
  await page.goto("/");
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
  const toc = page.getByRole("navigation", { name: "仿單章節目錄" });
  await expect(toc.locator("a")).toHaveCount(3);
  await expect(page.locator(".original-text").nth(0)).toHaveText("懷孕期間使用前應諮詢醫療人員。");
  await expect(page.locator(".original-text").nth(1)).toHaveText("可能發生噁心（Nausea）。");
  await expect(page.locator(".original-text").nth(2)).toHaveText("腎功能不全者應調整劑量。");
  await expect(page.getByRole("link", { name: "食藥署仿單頁", exact: true }))
    .toHaveAttribute("href", `https://mcp.fda.gov.tw/im_detail_1/${encodeURIComponent(license)}`);
  await expect(page.getByRole("link", { name: "健保給付", exact: true }))
    .toHaveAttribute("href", "https://lcctaiwan.github.io/chemodrugstable-query/nhi/?q=A000000001");
  await toc.locator("a").nth(1).click();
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

test("沒有結構化仿單只顯示基本資料和食藥署連結，不請求內容檔", async ({ page }) => {
  const requests = [];
  page.on("request", request => requests.push(request.url()));
  await page.goto(`/?license=${encodeURIComponent(noLabel)}`);
  await expect(page.locator(".badge")).toHaveText("尚無結構化仿單（連食藥署）");
  await expect(page.locator("#results article")).toContainText("丁測試口服液");
  await expect(page.locator("#results .resource-links a")).toHaveCount(1);
  await expect(page.locator(".label-section")).toHaveCount(0);
  expect(requests.some(url => url.includes("data/documents/"))).toBe(false);
});

test("清單分批顯示且不重複藥證", async ({ page }) => {
  await search(page, "容量測試藥品");
  await expect(page.locator("#results article")).toHaveCount(50);
  await page.getByRole("button", { name: "載入更多結果" }).click();
  await expect(page.locator("#results article")).toHaveCount(100);
  await page.getByRole("button", { name: "載入更多結果" }).click();
  await expect(page.locator("#results article")).toHaveCount(110);
  await expect(page.locator("#load-more")).toBeHidden();
  const licenses = await page.locator(".license-number").allTextContents();
  expect(new Set(licenses).size).toBe(110);
});

test("手機清單和長仿單無橫向捲動且無 console error", async ({ page }) => {
  const errors = [];
  page.on("pageerror", error => errors.push(error.message));
  page.on("console", message => { if (message.type() === "error") errors.push(message.text()); });
  for (const width of [320, 390]) {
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
