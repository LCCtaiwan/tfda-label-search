import base64
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError
from xml.sax.saxutils import escape

from tools.inserts.tfda_structured import (
    APIResponseError,
    MAX_RESPONSE_BYTES,
    ResponseTooLargeError,
    TFDAServerError,
    OfficialRedirect,
    NoDocumentError,
    Query,
    QueryError,
    _remove_invalid_xml_chars,
    build_url,
    fetch_xml,
    parse_xml,
    refresh,
    retry_delay,
)


WARNING = base64.b64encode("<p>請注意嚴重過敏反應。</p>".encode()).decode()
IMAGE = base64.b64encode(b"fake-image").decode()
SAMPLE = f"""<?xml version="1.0" encoding="UTF-8"?>
<ROOTDOCUMENT>
  <DOCUMENT>
    <INFO>
      <SNO>衛署藥製字第016162號</SNO>
      <CNAME>測試藥品</CNAME>
      <ENAME>TEST DRUG</ENAME>
      <DTYPE>須由醫師處方使用</DTYPE>
      <SNAME></SNAME>
      <VERSION>4</VERSION>
      <VDATE>2026-09-01</VDATE>
    </INFO>
    <CHARACT></CHARACT>
    <WARNING type="text" encode="1">{WARNING}</WARNING>
    <CONTENT>
      <SECTION LEVEL="1" ID="5" border="1" strong="1">
        <NO>5</NO><TITLE>警語及注意事項</TITLE>
        <SECTION LEVEL="2" ID="5.1">
          <NO>5.1</NO><TITLE>懷孕</TITLE>
          <VALUE type="text"><![CDATA[<p>懷孕期間可能發生<strong>噁心</strong>。</p>]]></VALUE>
          <VALUE type="image" encode="1" filenme="警語.jpg">{IMAGE}</VALUE>
          <SECTION LEVEL="3">
            <NO>5.1.1</NO><TITLE>嚴重皮膚不良反應應立即停藥。</TITLE>
          </SECTION>
        </SECTION>
      </SECTION>
    </CONTENT>
    <MAINFACTORY><FACNO>1</FACNO><FACNAME>測試藥廠</FACNAME><FACADD>測試地址</FACADD></MAINFACTORY>
    <COMPANY><COMNO>1</COMNO><COMNAME>測試公司</COMNAME><COMADD>公司地址</COMADD></COMPANY>
  </DOCUMENT>
</ROOTDOCUMENT>""".encode()


class StructuredInsertTests(unittest.TestCase):
    def test_date_read_timeout_is_240_and_license_timeout_remains_45(self):
        for query, timeout in ((Query(start_date="2026-09-01", end_date="2026-09-01"), 240),
                               (Query(license_code="01016162"), 45)):
            opener = MagicMock()
            response = opener.open.return_value.__enter__.return_value
            response.geturl.return_value = build_url(query)
            response.headers = {}
            response.read.return_value = SAMPLE
            with patch("tools.inserts.tfda_structured.build_opener", return_value=opener):
                self.assertEqual(fetch_xml(query), SAMPLE)
            self.assertEqual(opener.open.call_args.kwargs["timeout"], timeout)
            response.read.assert_called_once_with(256 * 1024 * 1024 + 1)

    def test_oversize_declared_length_is_rejected_without_read_or_retry(self):
        query = Query(start_date="2026-09-01", end_date="2026-09-01")
        opener = MagicMock()
        response = opener.open.return_value.__enter__.return_value
        response.geturl.return_value = build_url(query)
        response.headers = {"Content-Length": str(MAX_RESPONSE_BYTES + 1)}
        sleep = MagicMock()
        with patch("tools.inserts.tfda_structured.build_opener", return_value=opener):
            with self.assertRaisesRegex(ResponseTooLargeError, "256 MiB"):
                fetch_xml(query, sleep=sleep)
        response.read.assert_not_called()
        self.assertEqual(opener.open.call_count, 1)
        sleep.assert_not_called()

    def test_oversize_read_and_parse_raise_response_too_large(self):
        query = Query(start_date="2026-09-01", end_date="2026-09-01")
        payload = MagicMock()
        payload.__len__.return_value = MAX_RESPONSE_BYTES + 1
        opener = MagicMock()
        response = opener.open.return_value.__enter__.return_value
        response.geturl.return_value = build_url(query)
        response.headers = {}
        response.read.return_value = payload
        with patch("tools.inserts.tfda_structured.build_opener", return_value=opener):
            with self.assertRaisesRegex(ResponseTooLargeError, "256 MiB"):
                fetch_xml(query)
        response.read.assert_called_once_with(MAX_RESPONSE_BYTES + 1)
        self.assertEqual(opener.open.call_count, 1)
        with self.assertRaisesRegex(ResponseTooLargeError, "256 MiB"):
            parse_xml(payload, query)

    def test_transport_date_retries_are_spaced(self):
        query = Query(start_date="2026-09-01", end_date="2026-09-01")
        opener = MagicMock()
        opener.open.side_effect = TimeoutError("slow")
        sleep = MagicMock()
        with patch("tools.inserts.tfda_structured.build_opener", return_value=opener):
            with self.assertRaises(TimeoutError):
                fetch_xml(query, sleep=sleep)
        self.assertEqual(opener.open.call_count, 3)
        self.assertEqual([call.args[0] for call in sleep.call_args_list], [2, 4])

    def test_per_license_transport_retries_keep_two_second_spacing(self):
        for error in (TimeoutError("slow"),
                      HTTPError("https://mcp.fda.gov.tw", 429, "busy", {"Retry-After": "1"}, None)):
            with self.subTest(error=error):
                opener = MagicMock()
                opener.open.side_effect = error
                sleep = MagicMock()
                with patch("tools.inserts.tfda_structured.build_opener", return_value=opener):
                    with self.assertRaises(type(error)):
                        fetch_xml(Query(license_code="01016162"), sleep=sleep)
                self.assertEqual(opener.open.call_count, 3)
                self.assertEqual([call.args[0] for call in sleep.call_args_list], [2, 2])

    def test_retry_after_is_honored_and_bounded(self):
        delayed = HTTPError("https://mcp.fda.gov.tw", 429, "busy", {"Retry-After": "15"}, None)
        excessive = HTTPError("https://mcp.fda.gov.tw", 503, "busy", {"Retry-After": "600"}, None)
        invalid = HTTPError("https://mcp.fda.gov.tw", 503, "busy", {"Retry-After": "later"}, None)
        self.assertEqual(retry_delay(delayed, 0), 15)
        self.assertEqual(retry_delay(excessive, 0), 60)
        self.assertEqual(retry_delay(invalid, 2), 4)

    def test_license_and_nhi_build_official_query(self):
        url = build_url(Query(license_code="01016162", nhi_code="A016162100"))
        self.assertTrue(url.startswith("https://mcp.fda.gov.tw/Serv/Query.asmx/GetDrugDoc?"))
        self.assertIn("license=01016162", url)
        self.assertIn("s_code=A016162100", url)

    def test_query_rules_match_official_contract(self):
        for query in (
            Query(),
            Query(start_date="2026-09-01"),
            Query(start_date="2026-09-01", end_date="2026-09-02"),
            Query(start_date="2026-09-01", end_date="2026-09-11"),
            Query(license_code="bad"),
        ):
            with self.assertRaises(QueryError):
                query.normalized()
        normalized = Query(start_date="2026-09-01", end_date="2026-09-01").normalized()
        self.assertEqual(normalized.start_date, "2026/09/01")
        self.assertEqual(normalized.end_date, "2026/09/01")

    def test_html_error_prefixes_are_retryable_but_xml_html_fields_are_preserved(self):
        for payload in (b"<!DOCTYPE html><html>error</html>", b" \n<HTML>busy</HTML>",
                        b"\xef\xbb\xbf<html>error</html>", "<html>error</html>".encode("utf-16")):
            with self.subTest(payload=payload), self.assertRaises(TFDAServerError):
                parse_xml(payload, Query(start_date="2026-09-01", end_date="2026-09-01"))

    def test_error_redirect_is_rejected_before_following_and_transport_retries(self):
        url = "https://mcp.fda.gov.tw/index?aspxerrorpath=/Serv/Query.asmx/GetDrugDoc"
        with self.assertRaisesRegex(TFDAServerError, "aspxerrorpath"):
            OfficialRedirect().redirect_request(None, None, 302, "Found", {}, url)
        query = Query(start_date="2026-09-01", end_date="2026-09-01")
        opener = MagicMock()
        response = opener.open.return_value.__enter__.return_value
        response.headers = {}
        for redirected in (False, True):
            with self.subTest(redirected=redirected):
                opener.open.reset_mock()
                response.geturl.return_value = url if redirected else build_url(query)
                response.read.return_value = b"<!doctype html><html>error</html>"
                sleep = MagicMock()
                with patch("tools.inserts.tfda_structured.build_opener", return_value=opener):
                    with self.assertRaises(TFDAServerError):
                        fetch_xml(query, sleep=sleep)
                self.assertEqual(opener.open.call_count, 3)
                self.assertEqual([call.args[0] for call in sleep.call_args_list], [2, 4])

    def test_nested_sections_keep_title_content_and_path(self):
        result = parse_xml(
            SAMPLE,
            Query(license_code="01016162"),
            retrieved_at="2026-09-14T00:00:00+00:00",
        )
        document = result["documents"][0]
        self.assertEqual(document["license_no"], "衛署藥製字第016162號")
        self.assertEqual(document["version"], "4")
        self.assertEqual(document["warning"]["text"], "請注意嚴重過敏反應。")
        self.assertEqual(len(document["sections"]), 3)

        pregnancy = document["sections"][1]
        self.assertEqual(pregnancy["path"], ["警語及注意事項", "懷孕"])
        self.assertIn("噁心", pregnancy["content_text"])
        self.assertNotIn(IMAGE, json.dumps(pregnancy, ensure_ascii=False))
        self.assertEqual(pregnancy["images"][0]["filename"], "警語.jpg")

        level_three = document["sections"][2]
        self.assertIn("嚴重皮膚不良反應", level_three["search_text"])
        self.assertEqual(level_three["parent_id"], "5.1")
        self.assertIn("噁心", document["full_text"])

    def test_official_error_is_not_treated_as_empty_data(self):
        payload = "<Error><Message>請至少輸入一個查詢條件</Message></Error>".encode()
        with self.assertRaisesRegex(APIResponseError, "請至少輸入"):
            parse_xml(payload, Query(license_code="01016162"))

    def test_real_invalid_reference_keeps_characteristics_and_html_content(self):
        snippet = '【特性】 &#x1;&amp;nbsp;&lt;/span&gt;保留內容'
        payload = SAMPLE.replace(b"<CHARACT></CHARACT>", f"<CHARACT>{snippet}</CHARACT>".encode())
        query = Query(start_date="2022-08-01", end_date="2022-08-01")
        result = parse_xml(payload, query)
        characteristics = result["documents"][0]["characteristics"]
        self.assertEqual(characteristics["html"], "【特性】 &nbsp;</span>保留內容")
        self.assertEqual(characteristics["text"], "【特性】 保留內容")
        self.assertNotIn("\x01", result["documents"][0]["full_text"])
        self.assertEqual(result["invalid_xml_chars_removed"], 1)
        self.assertEqual(result["source"]["query"]["startdate"], "2022/08/01")

    def test_invalid_numeric_reference_ranges_case_and_leading_zeros(self):
        references = ("&#0;", "&#0001;", "&#x0001;", "&#X000B;", "&#12;", "&#31;",
                      "&#xD800;", "&#55296;", "&#xDFFF;", "&#xFFFE;", "&#65535;",
                      "&#x110000;", "&#1114112;", "&#" + "9" * 5000 + ";",
                      "&#x" + "0" * 5000 + "1;")
        for reference in references:
            with self.subTest(reference=reference[:40]):
                payload = SAMPLE.replace(b"<CHARACT></CHARACT>",
                                         f"<CHARACT>前{reference}後</CHARACT>".encode())
                result = parse_xml(payload, Query(license_code="01016162"))
                self.assertEqual(result["documents"][0]["characteristics"]["text"], "前後")
                self.assertEqual(result["invalid_xml_chars_removed"], 1)

    def test_valid_references_and_other_bytes_are_unchanged(self):
        references = (b"&amp;&#x4E2D;&#20013;&#9;&#10;&#13;&#32;&#xD7FF;&#xE000;"
                      b"&#xFFFD;&#x10000;&#x10FFFF;&#X000041;&#00065;")
        payload = b"<ROOTDOCUMENT>" + references + "原文".encode() + b"</ROOTDOCUMENT>"
        self.assertEqual(_remove_invalid_xml_chars(payload), (payload, 0))
        # XML itself requires lowercase x; cleanup still leaves valid values untouched.
        result = parse_xml(payload.replace(b"&#X", b"&#x"),
                           Query(start_date="2022-08-01", end_date="2022-08-01"))
        self.assertEqual(result["invalid_xml_chars_removed"], 0)
        named = SAMPLE.replace(b"<CHARACT></CHARACT>", b"<CHARACT>&amp;&#x4E2D;</CHARACT>")
        self.assertEqual(parse_xml(named, Query(license_code="01016162"))["documents"][0]
                         ["characteristics"]["text"], "&中")

    def test_raw_controls_removed_and_counted_with_references(self):
        controls = bytes(range(9)) + b"\x0b\x0c" + bytes(range(14, 32))
        payload = SAMPLE.replace(b"<CHARACT></CHARACT>",
                                 b"<CHARACT>before" + controls + b"&#1;after\t\n\r</CHARACT>")
        cleaned, count = _remove_invalid_xml_chars(payload)
        self.assertIn(b"beforeafter\t\n\r", cleaned)
        self.assertEqual(count, len(controls) + 1)
        result = parse_xml(payload, Query(license_code="01016162"))
        self.assertEqual(result["invalid_xml_chars_removed"], count)
        self.assertEqual(result["documents"][0]["characteristics"]["text"], "beforeafter")

    def test_utf16_cleanup_preserves_encoding_and_valid_characters(self):
        for encoding in ("utf-16", "utf-16-le", "utf-16-be"):
            with self.subTest(encoding=encoding):
                source = SAMPLE.decode().replace('encoding="UTF-8"', 'encoding="UTF-16"')
                source = source.replace("<CHARACT></CHARACT>",
                                        "<CHARACT>原文\x01&#X0001;&#x4E2D;</CHARACT>")
                result = parse_xml(source.encode(encoding), Query(license_code="01016162"))
                self.assertEqual(result["invalid_xml_chars_removed"], 2)
                self.assertEqual(result["documents"][0]["characteristics"]["text"], "原文中")

    def test_cleanup_does_not_bypass_doctype_and_entity_rejection(self):
        for declaration in ('<!DOCTYPE ROOTDOCUMENT>',
                            '<!DOCTYPE ROOTDOCUMENT [<!ENTITY value "&#1;">]>'):
            with self.subTest(declaration=declaration):
                payload = (declaration + '<ROOTDOCUMENT>\x01</ROOTDOCUMENT>').encode()
                with self.assertRaisesRegex(APIResponseError, "不允許的實體宣告"):
                    parse_xml(payload, Query(license_code="01016162"))

    def test_document_declarations_are_rejected_with_opening_byte_offset(self):
        declarations = (
            '<!DOCTYPE ROOTDOCUMENT>',
            '<!DOCTYPE ROOTDOCUMENT [<!ENTITY value "expanded">]>',
            '<!DOCTYPE ROOTDOCUMENT SYSTEM "file:///must-not-be-read">',
            '<!DOCTYPE ROOTDOCUMENT SYSTEM "https://example.invalid/<!DOCTYPE.dtd">',
            '<!ENTITY value "expanded">',  # Invalid outside a DTD; still reject.
        )
        for declaration in declarations:
            for encoding in ("utf-8", "utf-16-le", "utf-16-be"):
                with self.subTest(declaration=declaration, encoding=encoding):
                    source = '<?xml version="1.0"?>\n<!-- <!DOCTYPE decoy> -->\n'
                    source += declaration + '<ROOTDOCUMENT/>'
                    payload = source.encode(encoding)
                    offset = payload.index(declaration.encode(encoding))
                    with self.assertRaises(APIResponseError) as caught:
                        parse_xml(payload, Query(start_date="2022-04-30", end_date="2022-05-09"))
                    self.assertIn(f"byte offset={offset};", str(caught.exception))
                    self.assertIn("context[", str(caught.exception))

    def test_doctype_in_cdata_and_escaped_fields_is_preserved(self):
        html = '<!DOCTYPE html><html><body><p>原文 &amp; evidence</p></body></html>'
        original = '<![CDATA[<p>懷孕期間可能發生<strong>噁心</strong>。</p>]]>'
        for field in (f'<![CDATA[{html}]]>', escape(html)):
            for encoding in ("utf-8", "utf-16"):
                with self.subTest(field=field, encoding=encoding):
                    source = SAMPLE.decode().replace('encoding="UTF-8"', f'encoding="{encoding}"')
                    source = source.replace(original, field)
                    source = source.replace("測試藥品", "&lt;!DOCTYPE html&gt;")
                    source = source.replace("<ROOTDOCUMENT>", '<ROOTDOCUMENT xmlns="urn:tfda:test">')
                    source = source.replace("<DOCUMENT>", '<!-- <!DOCTYPE html> --><DOCUMENT>')
                    document = parse_xml(source.encode(encoding), Query(license_code="01016162"))["documents"][0]
                    self.assertEqual(document["drug_name_zh"], "<!DOCTYPE html>")
                    self.assertEqual(document["sections"][1]["content_html"], html)
                    self.assertEqual(document["sections"][1]["content_text"], "原文 & evidence")

    def test_billion_laughs_is_rejected_before_expansion_or_root_building(self):
        entities = ['<!ENTITY lol "lol">']
        for level in range(1, 10):
            reference = "lol" if level == 1 else f"lol{level - 1}"
            entities.append(f'<!ENTITY lol{level} "' + f'&{reference};' * 10 + '">')
        payload = ('<!DOCTYPE ROOTDOCUMENT [' + ''.join(entities)
                   + ']><ROOTDOCUMENT>&lol9;</ROOTDOCUMENT>').encode()
        builder = MagicMock()
        with patch("tools.inserts.tfda_structured.ET.TreeBuilder", return_value=builder):
            with self.assertRaisesRegex(APIResponseError, "不允許的實體宣告.*byte offset=0;"):
                parse_xml(payload, Query(license_code="01016162"))
        builder.start.assert_not_called()
        builder.data.assert_not_called()
        builder.close.assert_not_called()

    def test_malformed_second_document_has_precise_bounded_diagnostic(self):
        payload = SAMPLE.removesuffix(b"</ROOTDOCUMENT>") + b" " * 1000
        payload += b"\n<DOCUMENT><INFO>\t\r\n</DOCUMENT></ROOTDOCUMENT>" + b" " * 1000
        # Expat points at the mismatched element name, just after '</'.
        offset = payload.index(b"</DOCUMENT>", len(SAMPLE)) + 2
        with self.assertRaises(APIResponseError) as caught:
            parse_xml(payload, Query(start_date="2022-04-30", end_date="2022-05-09"))
        message = str(caught.exception)
        self.assertIn("mismatched tag", message)
        self.assertIn(f"byte offset={offset};", message)
        self.assertIn(r"\t\r\n</DOCUMENT>", message)
        self.assertNotIn("\n", message)
        self.assertNotIn("\t", message)
        self.assertLess(len(message), 1000)

        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "result.json"
            output.write_text('{"old": true}\n')
            with self.assertRaises(APIResponseError):
                refresh(Query(license_code="01016162"), output, fetch=lambda _: payload)
            self.assertEqual(output.read_text(), '{"old": true}\n')

    def test_targeted_empty_result_does_not_replace_previous_file(self):
        empty = b"<ROOTDOCUMENT></ROOTDOCUMENT>"
        with tempfile.TemporaryDirectory() as temp_dir:
            output = Path(temp_dir) / "result.json"
            output.write_text('{"old": true}\n', encoding="utf-8")
            with self.assertRaises(NoDocumentError):
                refresh(Query(license_code="01016162"), output, fetch=lambda query: empty)
            self.assertEqual(output.read_text(encoding="utf-8"), '{"old": true}\n')

    def test_download_failure_does_not_replace_previous_file(self):
        def fail(query):
            raise TimeoutError("temporary failure")

        with tempfile.TemporaryDirectory() as temp_dir:
            output = Path(temp_dir) / "result.json"
            output.write_text('{"old": true}\n', encoding="utf-8")
            with self.assertRaises(TimeoutError):
                refresh(Query(nhi_code="A016162100"), output, fetch=fail)
            self.assertEqual(output.read_text(encoding="utf-8"), '{"old": true}\n')

    def test_successful_refresh_is_atomic_and_searchable(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            output = Path(temp_dir) / "result.json"
            refresh(
                Query(nhi_code="A016162100"),
                output,
                fetch=lambda query: SAMPLE,
                retrieved_at="2026-09-14T00:00:00+00:00",
            )
            saved = json.loads(output.read_text(encoding="utf-8"))
        self.assertEqual(saved["document_count"], 1)
        self.assertIn("噁心", saved["documents"][0]["full_text"])


if __name__ == "__main__":
    unittest.main()
