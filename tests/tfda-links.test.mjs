import test from "node:test";
import assert from "node:assert/strict";
import { tfdaFallback } from "../web/tfda-links.js";

test("TFDA 備援只依完整藥證，站內全文優先", () => {
  const license_no = "衛署藥製字第044124號";
  const item = { license_no, pdf_urls: ["https://example.org/bad"] };
  const link = tfdaFallback(item);
  assert.equal(link.href, "https://mcp.fda.gov.tw/insert/pdfcasefile/i_38e7fa15-bb8b-4164-b0ed-494254dc6b20?c=2");
  assert.match(link.note, /2020-06-17/u);
  assert.equal(tfdaFallback({ ...item, document_path: "data/label.json" }), null);
  assert.equal(tfdaFallback({ license_no: "衛署藥輸字第044124號" }), null);
});

test("TFDA 可展開網頁、擬稿或同時上傳兩份時不指定 PDF", () => {
  const web = tfdaFallback({ license_no: "衛署藥製字第029836號" });
  assert.equal(web.label, "TFDA 網頁仿單");
  assert.equal(web.href, undefined);
  for (const license_no of ["衛署藥製字第057982號", "衛署藥輸字第022920號", "衛部藥製字第060827號"]) {
    const link = tfdaFallback({ license_no });
    assert.equal(link.label, "TFDA 仿單清單");
    assert.equal(link.href, undefined);
    assert.match(link.note, /擬稿|兩份/u);
  }
});
