import json
from pathlib import Path
import tempfile
import unittest

from tools.pipeline.static_release import approved_indication, active_catalog, build_release, StaticReleaseError
from tests.test_static_release import arguments

FIXTURE = Path(__file__).parent / "fixtures/pipeline_sources/licenses.raw"


class ApprovedIndicationTests(unittest.TestCase):
    def test_exact_official_field_is_preserved_verbatim_without_inference(self):
        source = "  原文\r\n第二行，含標點「甲」。  "
        self.assertEqual(approved_indication({"適應症": source}), source)
        self.assertEqual(approved_indication({}), "")
        self.assertEqual(approved_indication({"適應症": None}), "")
        self.assertEqual(approved_indication({"indications": "not the official field"}), "")
        with self.assertRaises(StaticReleaseError):
            approved_indication({"適應症": ["not text"]})
        rows = json.loads(FIXTURE.read_text())
        active = active_catalog({"records": rows})
        self.assertEqual(active[rows[0]["許可證字號"]]["approved_indication"], rows[0]["適應症"])
        self.assertEqual(active[rows[1]["許可證字號"]]["approved_indication"], "")

    def test_release_uses_snapshot_indication_for_every_license_including_no_label(self):
        rows = json.loads(FIXTURE.read_text())
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            args = arguments(root, "indications")
            build_release(args)
            release = root / "releases/indications"
            catalog = json.loads((release / "site/data/catalog.json").read_text())
            records = {row[0]: dict(zip(catalog["columns"], row)) for row in catalog["rows"]}
            self.assertEqual(records[rows[0]["許可證字號"]]["approved_indication"], rows[0]["適應症"])
            self.assertEqual(records[rows[1]["許可證字號"]]["approved_indication"], "")
            self.assertEqual(records[rows[1]["許可證字號"]]["document_path"], "")
            self.assertLessEqual((release / "site/data/catalog.json").stat().st_size, 10_000_000)
