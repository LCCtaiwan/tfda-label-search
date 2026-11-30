import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools.pipeline.fetch_structured import StructuredBatchError, fetch_batch


ROOT = Path(__file__).resolve().parents[1]


class StructuredBatchTests(unittest.TestCase):
    def payload(self, code: str) -> bytes:
        return (ROOT / "tests" / "fixtures" / f"structured-{code}.xml").read_bytes()

    def test_2000_item_batch_keeps_two_second_spacing_and_resumes(self):
        clock = [100.0]
        calls = []

        def sleep(seconds):
            clock[0] += seconds

        def fake_fetch(query):
            calls.append((query.license_code, clock[0]))
            clock[0] += 0.25
            return b"<ROOTDOCUMENT></ROOTDOCUMENT>"

        with tempfile.TemporaryDirectory() as directory, patch.dict(
            "os.environ", {"FORMULARY_CSV_URL": ""}
        ), patch("tools.pipeline.fetch_structured.time.monotonic", side_effect=lambda: clock[0]), patch(
            "tools.pipeline.fetch_structured.time.sleep", side_effect=sleep
        ):
            source = Path(directory) / "licenses.raw"
            source.write_text(json.dumps([
                {"許可證字號": f"衛署藥製字第{number:06d}號", "註銷狀態": "",
                 "中文品名": "合成測試藥品", "英文品名": "SYNTHETIC TEST DRUG",
                 "通關簽審文件編號": f"DHY001{number:06d}00"}
                for number in range(1, 2002)
            ], ensure_ascii=False), encoding="utf-8")
            output = Path(directory) / "structured"
            first = fetch_batch(source, output, max_items=2000, fetch=fake_fetch)
            self.assertEqual(first["attempted"], 2000)
            self.assertEqual(first["no_document"], 2000)
            self.assertEqual(first["remaining"], 1)
            self.assertFalse(first["complete"])
            self.assertEqual(len(calls), 2000)
            self.assertTrue(all(b[1] - a[1] == 2 for a, b in zip(calls, calls[1:])))

            second = fetch_batch(source, output, max_items=2000, fetch=fake_fetch)
            self.assertEqual(second["attempted"], 1)
            self.assertTrue(second["complete"])
            self.assertEqual(len({code for code, _ in calls}), 2001)
            state = json.loads((output / "state.json").read_text(encoding="utf-8"))
            self.assertEqual(len(state["items"]), 2001)

    def test_batch_rejects_limits_outside_1_to_2000(self):
        with tempfile.TemporaryDirectory() as directory:
            for limit in (0, 2001):
                with self.subTest(limit=limit), self.assertRaisesRegex(ValueError, "1 到 2000"):
                    fetch_batch(
                        ROOT / "tests" / "fixtures" / "pipeline_sources" / "licenses.raw",
                        Path(directory) / "structured",
                        max_items=limit,
                    )

    def test_batch_resumes_without_downloading_completed_license_again(self):
        calls = []

        def fake_fetch(query):
            calls.append(query.license_code)
            return self.payload(query.license_code)

        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "structured"
            first = fetch_batch(
                ROOT / "tests" / "fixtures" / "pipeline_sources" / "licenses.raw",
                output,
                max_items=1,
                request_delay=0,
                fetch=fake_fetch,
            )
            second = fetch_batch(
                ROOT / "tests" / "fixtures" / "pipeline_sources" / "licenses.raw",
                output,
                max_items=10,
                request_delay=0,
                fetch=fake_fetch,
            )
            files = sorted((output / "documents").rglob("*.json"))

        self.assertEqual(first["downloaded"], 1)
        self.assertEqual(first["remaining"], 1)
        self.assertTrue(second["complete"])
        self.assertEqual(calls, ["01016162", "51123456"])
        self.assertEqual(len(files), 2)
        self.assertEqual({path.parent.name for path in files}, {"01", "51"})
        self.assertRegex(second["initial_started_on"], r"^\d{4}-\d{2}-\d{2}$")

    def test_failure_is_saved_and_retried_on_next_run(self):
        attempts = 0

        def flaky(query):
            nonlocal attempts
            attempts += 1
            if attempts == 1:
                raise TimeoutError("temporary")
            return self.payload(query.license_code)

        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "structured"
            source = ROOT / "tests" / "fixtures" / "pipeline_sources" / "licenses.raw"
            with self.assertRaises(StructuredBatchError):
                fetch_batch(source, output, max_items=1, request_delay=0, fetch=flaky)
            failed = json.loads((output / "state.json").read_text(encoding="utf-8"))
            self.assertEqual(failed["items"]["衛署藥製字第016162號"]["status"], "failed")
            report = fetch_batch(source, output, max_items=1, request_delay=0, fetch=flaky)

        self.assertEqual(report["downloaded"], 1)
        self.assertEqual(attempts, 2)

    def test_targeted_empty_response_is_a_completed_no_document_result(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "structured"
            source = ROOT / "tests" / "fixtures" / "pipeline_sources" / "licenses.raw"
            report = fetch_batch(
                source,
                output,
                max_items=1,
                request_delay=0,
                fetch=lambda _query: b"<ROOTDOCUMENT></ROOTDOCUMENT>",
            )
            self.assertEqual(report["no_document"], 1)
            self.assertEqual(report["remaining"], 1)

            state_path = output / "state.json"
            state = json.loads(state_path.read_text(encoding="utf-8"))
            state["items"]["衛署藥製字第016162號"]["checked_at"] = "2020-01-01T00:00:00+00:00"
            state_path.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")
            retried = fetch_batch(
                source,
                output,
                max_items=1,
                request_delay=0,
                fetch=lambda query: self.payload(query.license_code),
            )
            self.assertEqual(retried["downloaded"], 1)

    def test_stale_no_document_items_remain_pending_until_each_is_rechecked(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "structured"
            source = ROOT / "tests" / "fixtures" / "pipeline_sources" / "licenses.raw"
            fetch_batch(
                source,
                output,
                max_items=10,
                request_delay=0,
                fetch=lambda _query: b"<ROOTDOCUMENT></ROOTDOCUMENT>",
            )
            state_path = output / "state.json"
            state = json.loads(state_path.read_text(encoding="utf-8"))
            for item in state["items"].values():
                item["checked_at"] = "2020-01-01T00:00:00+00:00"
            state_path.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")
            report = fetch_batch(
                source,
                output,
                max_items=1,
                request_delay=0,
                fetch=lambda _query: b"<ROOTDOCUMENT></ROOTDOCUMENT>",
            )

        self.assertEqual(report["attempted"], 1)
        self.assertEqual(report["remaining"], 1)
        self.assertFalse(report["complete"])


if __name__ == "__main__":
    unittest.main()
