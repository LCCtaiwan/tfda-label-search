"""Only synthetic HTML, names, billing codes and URLs are used here."""

from email.message import Message
import io
from pathlib import Path
import subprocess
import unittest
from unittest.mock import Mock, patch
from urllib.parse import parse_qs
from urllib.request import HTTPCookieProcessor, Request

from tools.pipeline import hospital_lookup as lookup


ROOT = Path(__file__).resolve().parents[1]
URL = "https://lookup.invalid/query.aspx"
FORM = '''<form action="/wrong"><input type="hidden" name="__VIEWSTATE" value="a&amp;b">
<input TYPE="HIDDEN" name="__EVENTVALIDATION" value="token+value">
<input type="hidden" name="extra" value="">
<input type="submit" name="btnWordQry" value="合成查詢"></form>'''


def row(code="SYNTH-001", number="衛部藥製字第990001號", status="使用中", tag="td"):
    cells = [code, "合成藥名", "", "合成製造商", number, "", "", "", "", status]
    return "<tr>" + "".join(f"<{tag}><span>{cell}</span></{tag}>" for cell in cells) + "</tr>"


def response(html, url=URL):
    result = io.BytesIO(html.encode("utf-8"))
    result.geturl = lambda: url
    result.headers = Message()
    result.headers["Content-Type"] = "text/html; charset=utf-8"
    return result


class HospitalLookupTests(unittest.TestCase):
    def test_parse_headers_duplicates_whitespace_and_import(self):
        html = "<table>" + row("批價碼", "許可字號", "藥檔狀態", "th")
        html += row(status="停用") + row(number=" 衛部藥製 字第\n990002 號&nbsp;")
        html += row(number="衛部藥製字第990003號", status="停用")
        html += row("SYNTH-002", "無 / 專案進口", "停用") + row("SYNTH-003", " &nbsp; ")
        html += row("SYNTH-004", "專案進口") + row("SYNTH-005", "", "停用") + row("SYNTH-005")
        html += row("批價碼", "許可字號", "狀態")
        html += "<tr><td>too short</td></tr>" + row("", "") + "</table>"
        self.assertEqual(lookup.parse_results(html), {
            "SYNTH-001": {"license": "衛部藥製字第990002號", "status": "使用中"},
            "SYNTH-002": {"license": "無/專案進口", "status": "停用"},
            "SYNTH-003": {"license": "", "status": "使用中"},
            "SYNTH-004": {"license": "專案進口", "status": "使用中"},
            "SYNTH-005": {"license": "衛部藥製字第990001號", "status": "使用中"},
        })

    def test_parse_nested_layout_table(self):
        self.assertEqual(len(lookup.parse_results("<table><tr><td><table>" + row() + "</table></td></tr></table>")), 1)

    def test_fetch_webforms_headers_cookie_session_and_post_to_original_url(self):
        opener = Mock()
        opener.open.side_effect = [response(FORM), response("<table>" + row() + "</table>")]
        with patch.object(lookup, "build_opener", return_value=opener) as build:
            result = lookup.fetch(URL)
        self.assertIn("SYNTH-001", result)
        self.assertIsInstance(build.call_args.args[0], HTTPCookieProcessor)
        self.assertIsNotNone(build.call_args.args[0].cookiejar)
        self.assertIsInstance(build.call_args.args[1], lookup._HTTPSRedirect)
        self.assertEqual(opener.open.call_count, 2)
        for call in opener.open.call_args_list:
            request = call.args[0]
            self.assertEqual(request.full_url, URL)
            self.assertEqual(call.kwargs, {"timeout": 300})
            self.assertTrue(request.get_header("User-agent").startswith("Mozilla/"))
            self.assertEqual(request.get_header("Accept-language"), "zh-TW,zh;q=0.9")
        get, post = [call.args[0] for call in opener.open.call_args_list]
        self.assertEqual(get.get_method(), "GET")
        self.assertEqual(post.get_method(), "POST")
        self.assertEqual(parse_qs(post.data.decode(), keep_blank_values=True), {
            "__VIEWSTATE": ["a&b"], "__EVENTVALIDATION": ["token+value"], "extra": [""],
            "tbxWord1": [""], "btnWordQry": ["合成查詢"], "chlQry1_2$0": ["0"],
            "chlQry1_2$1": ["1"], "ddlCulture": ["zh-tw"],
        })

    def test_fetch_rejects_non_https_and_downgrade_redirects(self):
        for url in ("http://lookup.invalid/", "file:///synthetic", "https:///missing-host"):
            with self.subTest(url=url), patch.object(lookup, "build_opener") as build:
                with self.assertRaises(ValueError):
                    lookup.fetch(url)
                build.assert_not_called()
        with self.assertRaises(ValueError):
            lookup._HTTPSRedirect().redirect_request(Request(URL), None, 302, "", {}, "http://lookup.invalid/")
        opener = Mock()
        opener.open.return_value = response(FORM, "http://lookup.invalid/")
        with patch.object(lookup, "build_opener", return_value=opener), self.assertRaises(ValueError):
            lookup.fetch(URL)
        self.assertEqual(opener.open.call_count, 1)

    def test_response_limit_on_both_get_and_post_and_exact_boundary(self):
        self.assertEqual(lookup.MAX_RESPONSE_BYTES, 32 * 1024 * 1024)
        table = "<table>" + row() + "</table>"
        limit = max(len(FORM.encode()), len(table.encode()))
        for pages in ((FORM + " " * limit,), (FORM, table + " " * limit)):
            opener = Mock()
            opener.open.side_effect = [response(page) for page in pages]
            with patch.object(lookup, "MAX_RESPONSE_BYTES", limit), patch.object(lookup, "build_opener", return_value=opener):
                with self.assertRaises(ValueError):
                    lookup.fetch(URL)
        padded = table + " " * (limit - len(table.encode()))
        opener = Mock()
        opener.open.side_effect = [response(FORM), response(padded)]
        with patch.object(lookup, "MAX_RESPONSE_BYTES", limit), patch.object(lookup, "build_opener", return_value=opener):
            self.assertIn("SYNTH-001", lookup.fetch(URL))

    def test_malformed_forms_empty_results_and_network_errors_fail_without_private_details(self):
        for pages in (("<html>blank</html>",), (FORM.replace('name="btnWordQry"', 'name="other"'),),
                      (FORM, "<table><tr><td>error</td></tr></table>")):
            opener = Mock()
            opener.open.side_effect = [response(page) for page in pages]
            with patch.object(lookup, "build_opener", return_value=opener), self.assertRaisesRegex(ValueError, "^院內查詢失敗$"):
                lookup.fetch(URL)
        opener = Mock()
        opener.open.side_effect = OSError(URL + " SYNTH-PRIVATE 合成私密品名")
        with patch.object(lookup, "build_opener", return_value=opener), self.assertRaisesRegex(ValueError, "^院內查詢失敗$"):
            lookup.fetch(URL)

    def test_workflow_url_is_only_a_secret_reference(self):
        workflow = (ROOT / ".github/workflows/refresh-data.yml").read_text()
        step = workflow.split("      - name: Update private mapping and license priority\n", 1)[1].split("\n      - ", 1)[0]
        expected = "          FORMULARY_LOOKUP_URL: ${{ secrets.FORMULARY_LOOKUP_URL }}"
        self.assertIn(expected, step.split("        run:", 1)[0])
        self.assertEqual(workflow.count("FORMULARY_LOOKUP_URL"), 2)
        self.assertNotIn("FORMULARY_LOOKUP_URL", workflow.replace(expected, ""))

    def test_tracked_files_do_not_contain_private_hostname_keyword(self):
        result = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, check=True, capture_output=True)
        keyword = ("tzu" + "chi").encode()
        for name in result.stdout.decode().split("\0"):
            path = ROOT / name
            if name and path.is_file():
                self.assertNotIn(keyword, path.read_bytes().lower(), f"private hostname keyword in tracked file: {name}")


if __name__ == "__main__":
    unittest.main()
