"""Recover layout from TFDA markup without publishing markup or replacing text."""

from html.parser import HTMLParser
import re


_EMPHASIS = {"strong", "b", "u", "h1", "h2", "h3", "h4", "h5", "h6"}
_BLOCKS = {"br", "div", "p", "h1", "h2", "h3", "h4", "h5", "h6"}
_PARENTS = {
    # Tables may be part of a list item or nested inside another cell.
    "table": {None, "td", "th", "li"}, "tr": {"table"}, "td": {"tr"}, "th": {"tr"},
    "ul": {None, "li", "td", "th"}, "ol": {None, "li", "td", "th"}, "li": {"ul", "ol", "td"},
}


class _Layout(HTMLParser):
    # Each entry starts at a UTF-16 offset so the browser can slice content_text.
    def __init__(self, text):
        super().__init__(convert_charrefs=True)
        self.text = text
        self.last = self.pos = self.units = 0
        self.events = []
        self.stack = []
        self.emphasis = 0
        self.lines = []

    def flush(self):
        if not self.lines:
            return
        kind = "p"
        if self.stack and self.stack[-1] not in ("td", "th", "li"):
            raise ValueError("text outside a cell or list item")
        if all(mark for _, mark in self.lines) and sum(len(s) for s, _ in self.lines) <= 80:
            kind = "h"
        self.events.append([self.units, kind])
        for line, _ in self.lines:
            for word in line.split():
                while self.pos < len(self.text) and self.text[self.pos].isspace():
                    self.pos += 1
                if not self.text.startswith(word, self.pos):
                    raise ValueError("source text differs")
                self.pos += len(word)
        while self.pos < len(self.text) and self.text[self.pos].isspace():
            self.pos += 1
        self.units += len(self.text[self.last:self.pos].encode("utf-16-le")) // 2
        self.last = self.pos
        self.lines.clear()

    def handle_data(self, data):
        if data.strip():
            self.lines.append((data, self.emphasis > 0))

    def handle_starttag(self, tag, attrs):
        if tag in _EMPHASIS:
            self.emphasis += 1
        if tag in _BLOCKS or tag in _PARENTS:
            self.flush()
        if tag in _PARENTS:
            parent = self.stack[-1] if self.stack else None
            if parent not in _PARENTS[tag]:
                raise ValueError("irregular structure")
            self.stack.append(tag)
            event = [self.units, tag]
            if tag in ("td", "th"):
                attrs = dict(attrs)
                spans = [attrs.get(k, "1") for k in ("rowspan", "colspan")]
                if not all(re.fullmatch(r"[1-9][0-9]{0,2}", v or "") for v in spans):
                    raise ValueError("invalid span")
                if spans != ["1", "1"]:
                    event.extend(map(int, spans))
            elif tag in ("ol", "li"):
                number = dict(attrs).get("start" if tag == "ol" else "value")
                if number and re.fullmatch(r"-?[0-9]{1,6}", number):
                    event.append(int(number))
            self.events.append(event)

    def handle_endtag(self, tag):
        if tag in _EMPHASIS:
            self.emphasis = max(0, self.emphasis - 1)
        if tag in _BLOCKS or tag in _PARENTS:
            self.flush()
        if tag in _PARENTS:
            if not self.stack or self.stack.pop() != tag:
                raise ValueError("unbalanced structure")
            self.events.append([self.units, "end"])


def label_layout(section):
    html = section.get("content_html")
    text = section.get("content_text")
    if not html or not text:
        return []
    parser = _Layout(text)
    try:
        parser.feed(html)
        parser.close()
        parser.flush()
    except (ValueError, AssertionError):
        return []
    if parser.stack or parser.pos != len(text) or len(parser.events) < 2:
        return []
    return parser.events
