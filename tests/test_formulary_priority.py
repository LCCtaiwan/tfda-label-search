from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

from tools.pipeline.formulary_priority import optional_priority, prioritize
from tools.pipeline.fetch_structured import fetch_batch
from tools.pipeline.static_release import active_catalog
from tools.sources import official


FIXTURES = Path(__file__).parent / "fixtures"
SOURCES = FIXTURES / "pipeline_sources"
A = "衛署藥製字第016162號"
B = "衛部藥製字第123456號"
PRIVATE = "Privatehospitalingredient"


class FormularyPriorityTests(unittest.TestCase):
    def active(self):
        return active_catalog(official.build_bundle("licenses", (SOURCES / "licenses.raw").read_bytes(), allow_small=True))

    def test_stable_tiers_brand_then_ingredient_then_atc(self):
        active = self.active()
        active.update({"C": {"license_code": "", "drug_name_en": "Other"}, "D": {"license_code": "", "drug_name_en": "Other"},
                       "E": {"license_code": "", "drug_name_en": "Brandx Tablet"}})
        # (Test) 是官方成分詞，只算成分層；(Brandx) 才是商品名。
        csv = "藥名,ATC碼,狀態\nSomething (Brandx),,使用中\nZzz (Test),,使用中\nOther,,停用\n"
        ordered, counts = prioritize(["C", A, "D", "E"], active, SOURCES, csv.encode())
        self.assertEqual(ordered, ["E", A, "C", "D"])
        self.assertEqual(counts, {"tier1": 1, "tier2": 1, "tier3": 0, "tier4": 2})

    def test_disabled_partial_atc_and_generic_names_do_not_promote(self):
        payload = "\ufeff藥名,ATC碼,狀態\nTEST,A01AA01,停用\nZzz,A01AA0,使用中\nTablet (Tablet),,使用中\n"
        ordered, counts = prioritize([A, B], self.active(), SOURCES, payload.encode())
        self.assertEqual(ordered, [A, B])
        self.assertEqual(counts, {"tier1": 0, "tier2": 0, "tier3": 0, "tier4": 2})

    def test_atc_only_is_fallback_and_name_beats_outdated_atc(self):
        _, counts = prioritize([A], self.active(), SOURCES, "藥名,ATC碼,狀態\nZzz (Qqq),A01AA01,使用中\n".encode())
        self.assertEqual(counts["tier3"], 1)
        # 院內 ATC 為舊碼（如 L01XC41）時，商品名仍可優先。
        active = self.active()
        active["E"] = {"license_code": "", "drug_name_en": "Brandx"}
        _, counts = prioritize(["E"], active, SOURCES, "藥名,ATC碼,狀態\nSomething（Brandx）,L01XC41,使用中\n".encode())
        self.assertEqual(counts["tier1"], 1)

    def test_ingredient_tier_prefers_closer_hospital_name(self):
        active = self.active()
        active.update({"F": {"license_code": "", "drug_name_en": "Alpha"}, "G": {"license_code": "", "drug_name_en": "Alpha Beta Gamma"}})
        ordered, counts = prioritize(["F", "G"], active, SOURCES, "藥名,ATC碼,狀態\nAlpha Beta Gamma,,使用中\n".encode())
        self.assertEqual(ordered, ["G", "F"])
        self.assertEqual(counts["tier2"], 2)

    def test_each_hospital_row_gets_its_closest_license_first(self):
        active = self.active()
        active.update({"F": {"license_code": "", "drug_name_en": "Commonx"}, "G": {"license_code": "", "drug_name_en": "Commonx"},
                       "H": {"license_code": "", "drug_name_en": "Rareone Commonx"}})
        csv = "藥名,ATC碼,狀態\nCommonx,,使用中\nRareone Commonx vial,,使用中\n"
        ordered, _ = prioritize(["F", "G", "H"], active, SOURCES, csv.encode())
        self.assertEqual(ordered[0], "H")

    def test_secret_unset_download_error_or_invalid_csv_falls_back_without_leaks(self):
        for secret, download in [
            ("", lambda _: self.fail("unset secret must not download")),
            ("https://private.invalid/secret", lambda _: (_ for _ in ()).throw(ValueError(PRIVATE))),
            ("https://private.invalid/secret", lambda _: f"private,{PRIVATE}".encode()),
        ]:
            with self.subTest(secret=bool(secret)), patch.dict(os.environ, {"FORMULARY_CSV_URL": secret}), redirect_stdout(io.StringIO()) as log:
                ordered = optional_priority([A, B], self.active(), SOURCES, download=download)
            self.assertEqual(ordered, [A, B])
            self.assertIn("Warning:", log.getvalue())
            self.assertNotIn(PRIVATE, log.getvalue())
            self.assertNotIn("private.invalid", log.getvalue())

    def test_priority_affects_pending_only_and_never_persists_formulary(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "official"
            shutil.copytree(SOURCES, source)
            # Use a private token only in the in-memory hospital CSV and official
            # name passed to prioritization. It must not enter structured state.
            payload = f"藥名,ATC碼,狀態\nNew {PRIVATE},A01AA02,使用中\n".encode()
            calls = []
            real_priority = optional_priority
            def priority(pending, active, source_dir):
                return real_priority(pending, active, source_dir, download=lambda _: payload)
            def fetch(query):
                calls.append(query.license_code)
                return (FIXTURES / f"structured-{query.license_code}.xml").read_bytes()
            output = root / "structured"
            with patch.dict(os.environ, {"FORMULARY_CSV_URL": "https://private.invalid/secret"}), patch("tools.pipeline.fetch_structured.optional_priority", side_effect=priority), redirect_stdout(io.StringIO()) as log:
                first = fetch_batch(source / "licenses.raw", output, max_items=1, request_delay=0, fetch=fetch)
                second = fetch_batch(source / "licenses.raw", output, max_items=1, request_delay=0, fetch=fetch)
            self.assertEqual(calls, ["51123456", "01016162"])
            self.assertFalse(first["complete"])
            self.assertTrue(second["complete"])
            self.assertIn("priority tier2: 1", log.getvalue())
            for value in [log.getvalue(), json.dumps(first), json.dumps(second), *(path.read_text() for path in output.rglob("*.json"))]:
                self.assertNotIn(PRIVATE, value)
                self.assertNotIn("private.invalid", value)
