import unittest
from tools.pipeline.label_layout import label_layout


class LabelLayoutTest(unittest.TestCase):
    def test_original_utf16_positions_and_nested_list(self):
        section = {
            "content_text": "標題𠀀 甲 乙 丙",
            "content_html": '<p><u>標題𠀀</u></p><ol start="3"><li>甲<br>乙<ul><li>丙</li></ul></li></ol>',
        }
        self.assertEqual(label_layout(section), [
            [0, "h"], [5, "ol", 3], [5, "li"], [5, "p"], [7, "p"],
            [9, "ul"], [9, "li"], [9, "p"], *([[10, "end"]] * 4),
        ])

    def test_table_keeps_empty_cells_and_spans_without_source_attributes(self):
        section = {
            "content_text": "甲乙 5.4 mg",
            "content_html": '<table onclick="alert(1)"><tr><th colspan="2">甲</th></tr>'
                            '<tr><td>乙</td><td></td></tr><tr><td><p>5.4&nbsp;mg</p></td></tr></table>',
        }
        layout = label_layout(section)
        self.assertIn([0, "th", 1, 2], layout)
        self.assertIn([3, "td"], layout)
        self.assertEqual([e[0] for e in layout if e[1] == "p"], [0, 1, 3])
        self.assertNotIn("onclick", str(layout))

    def test_unreliable_or_unavailable_markup_falls_back_to_plain_text(self):
        for html in ["", "<p>甲</p><p>丙</p>", "<table><tr><td>甲乙", "<table>甲乙</table>",
                     '<table><tr><td colspan="x">甲乙</td></tr></table>']:
            self.assertEqual(label_layout({"content_text": "甲乙", "content_html": html}), [])

    def test_nested_tables_and_direct_cell_list_items_keep_the_parent(self):
        nested = "<table><tr><td>乙</td></tr></table>"
        for parent in ("td", "th"):
            html = f"<table><tr><{parent}>甲{nested}丙</{parent}></tr></table>"
            layout = label_layout({"content_text": "甲 乙 丙", "content_html": html})
            self.assertEqual([e[1] for e in layout], [
                "table", "tr", parent, "p", "table", "tr", "td", "p",
                "end", "end", "end", "p", "end", "end", "end",
            ])
            self.assertEqual([e[0] for e in layout if e[1] == "p"], [0, 2, 4])
        for html in (
            f"<ol><li>甲{nested}</li></ol>",
            "<table><tr><td>甲<li>乙</li></td></tr></table>",
        ):
            layout = label_layout({"content_text": "甲 乙", "content_html": html})
            self.assertIn("li", [e[1] for e in layout])
            self.assertEqual([e[0] for e in layout if e[1] == "p"], [0, 2])
        for html in (
            f"<table><tr>{nested}</tr></table>",
            "<table><tr><li>乙</li></tr></table>",
            "<table><tr><td><table><tr><td>乙</td></tr></td></tr></table>",
        ):
            self.assertEqual(label_layout({"content_text": "乙", "content_html": html}), [])
