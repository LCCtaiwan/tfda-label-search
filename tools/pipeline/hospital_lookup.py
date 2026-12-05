"""Read a private WebForms lookup in memory; never log URLs or response data."""

from html.parser import HTMLParser
from http.cookiejar import CookieJar
import re
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPCookieProcessor, HTTPRedirectHandler, Request, build_opener


MAX_RESPONSE_BYTES = 32 * 1024 * 1024
TIMEOUT = 300
HEADERS = {"User-Agent": "Mozilla/5.0", "Accept-Language": "zh-TW,zh;q=0.9"}


class _Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.hidden = {}
        self.button = None
        self.rows = []
        self.tables = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "input":
            name = attrs.get("name")
            if name and (attrs.get("type") or "").lower() == "hidden":
                self.hidden[name] = attrs.get("value") or ""
            if name == "btnWordQry":
                self.button = attrs.get("value") or ""
        if tag == "table":
            self.tables.append({"row": None, "cell": None})
        elif self.tables:
            table = self.tables[-1]
            if tag == "tr":
                table.update(row=[], cell=None)
            elif tag in {"td", "th"} and table["row"] is not None:
                table["cell"] = []

    def handle_data(self, data):
        if self.tables and self.tables[-1]["cell"] is not None:
            self.tables[-1]["cell"].append(data)

    def handle_endtag(self, tag):
        if not self.tables:
            return
        table = self.tables[-1]
        if tag in {"td", "th"} and table["cell"] is not None:
            table["row"].append("".join(table["cell"]).strip())
            table["cell"] = None
        elif tag == "tr" and table["row"] is not None:
            self.rows.append(table["row"])
            table.update(row=None, cell=None)
        elif tag == "table":
            self.tables.pop()


def parse_results(html: str) -> dict[str, dict]:
    page = _Page()
    page.feed(html)
    result = {}
    for cells in page.rows:
        if len(cells) < 10 or not cells[0] or cells[0] == "批價碼":
            continue
        code, status = cells[0], cells[-1]
        if code not in result or (status == "使用中" and result[code]["status"] != "使用中"):
            result[code] = {"license": re.sub(r"\s+", "", cells[4]), "status": status}
    return result


def _https(url):
    parts = urlsplit(url)
    if parts.scheme != "https" or not parts.hostname:
        raise ValueError("查詢頁必須使用 HTTPS")


class _HTTPSRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        _https(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch(url: str) -> dict:
    try:
        _https(url)
        opener = build_opener(HTTPCookieProcessor(CookieJar()), _HTTPSRedirect())

        def read(data=None):
            request = Request(url, data=data, headers=HEADERS)
            with opener.open(request, timeout=TIMEOUT) as response:
                _https(response.geturl())
                payload = response.read(MAX_RESPONSE_BYTES + 1)
                if len(payload) > MAX_RESPONSE_BYTES:
                    raise ValueError("查詢頁回應超過上限")
                return payload.decode(response.headers.get_content_charset() or "utf-8")

        page = _Page()
        page.feed(read())
        if not page.hidden or page.button is None:
            raise ValueError("查詢頁表單不完整")
        fields = {**page.hidden, "tbxWord1": "", "btnWordQry": page.button,
                  "chlQry1_2$0": "0", "chlQry1_2$1": "1", "ddlCulture": "zh-tw"}
        result = parse_results(read(urlencode(fields).encode("utf-8")))
        if not result:
            raise ValueError("查詢頁沒有資料列")
        return result
    except Exception:
        # Network and decoding exceptions can include the secret URL or response.
        raise ValueError("院內查詢失敗") from None
