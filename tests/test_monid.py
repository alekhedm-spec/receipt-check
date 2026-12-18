import base64
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
import httpx
from main import app
import monid_ocr as ocr


def completed(text="DEMO\nTOTAL 12.40 EUR", confidence="high", status=200):
    return dict(status="COMPLETED", providerResponse=dict(httpStatus=status),
                output=dict(text=text, confidence=confidence))


class MonidTests(unittest.TestCase):
    def test_total_line_endings(self):
        for ending in ("\n", "\r\n", "\r"):
            with self.subTest(ending=repr(ending)):
                text = ending.join(("DEMO", "TOTAL 12.40 EUR", ""))
                self.assertEqual(ocr.parse_run(completed(text)), {"source": "monid", "cents": 1240})
                text = ending.join(("TOTAL INVALID", "TOTAL 12.40 EUR", ""))
                self.assertEqual(ocr.parse_run(completed(text)), {"source": "uncertain", "cents": None})

    def test_pdf_really_has_conflicting_text_layer(self):
        self.assertEqual(ocr.pdf_total(), 1000)
        self.assertEqual(hashlib.sha256(ocr.PNG.read_bytes()).hexdigest(), ocr.PNG_SHA256)

    def test_one_authenticated_call_with_only_pinned_png(self):
        requests = []
        def check(request):
            requests.append(request)
            self.assertEqual(str(request.url), "https://api.monid.ai/v1/run")
            self.assertEqual(request.method, "POST")
            self.assertEqual(request.headers["Authorization"], "Bearer test-only")
            body = json.loads(request.content)
            self.assertEqual(body["tag"], "receipt-check-synthetic-demo")
            self.assertEqual(body["provider"], "api.strale.io")
            self.assertEqual(body["endpoint"], "/x402/image-to-text")
            self.assertEqual(body["maxCost"], .07)
            self.assertEqual(set(body["input"]["queryParams"]), {"base64"})
            self.assertEqual(base64.b64decode(body["input"]["queryParams"]["base64"]), ocr.PNG.read_bytes())
            return httpx.Response(200, json=completed())
        self.assertEqual(ocr.run_once("test-only", httpx.MockTransport(check)), {"source":"monid","cents":1240})
        self.assertEqual(len(requests), 1)

    def test_never_follows_redirects(self):
        requests = []
        def check(request):
            requests.append(request)
            return httpx.Response(302, headers={"Location": "https://example.invalid/"})
        result = ocr.run_once("test-only", httpx.MockTransport(check))
        self.assertEqual(result["source"], "unavailable")
        self.assertEqual(len(requests), 1)

    def test_refuses_a_replaced_fixture_without_network(self):
        with tempfile.TemporaryDirectory() as d:
            replacement = Path(d)/"replacement.png"
            replacement.write_bytes(b"not the allowed image")
            with patch.object(ocr,"PNG",replacement):
                with self.assertRaises(ValueError):
                    ocr.run_once("test-only", httpx.MockTransport(lambda _: self.fail("network call")))

    def test_unreliable_output_does_not_invent_an_amount(self):
        runs = [completed("TOTAL 12.40 EUR", "low"), completed("TOTAL 12.40 EUR\nTOTAL INVALID"),
                completed("12.40 EUR"), completed("TOTAL 12.40 EUR\nTOTAL 12.40 EUR"), completed(status=403),
                completed(confidence=True), {"status": "BLOCKED"}, {}, []]
        for run in runs:
            with self.subTest(run=run):
                self.assertIsNone(ocr.parse_run(run)["cents"])

    def test_local_record_only_contains_derived_amount_and_provenance(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/"test.json"
            self.assertEqual(ocr.read_saved(path)["source"], "simulation")
            ocr.save(ocr.parse_run(completed()), path)
            self.assertEqual(set(json.loads(path.read_text())), {"cents","fixture","source"})
            self.assertEqual(ocr.read_saved(path), {"source":"monid","cents":1240})
            path.write_text('{"source":"monid","cents":1240}')
            self.assertEqual(ocr.read_saved(path), {"source":"unavailable","cents":None})

    def test_ui_api_uses_observed_sum_not_a_hardcoded_mismatch(self):
        with patch("main.read_saved", return_value={"source":"monid", "cents":1000}):
            self.assertEqual(TestClient(app).get("/api/cases/monid").json()["status"], "DRAFT_READY")
        with patch("main.read_saved", return_value={"source":"monid", "cents":1234}):
            result = TestClient(app).get("/api/cases/monid?lang=fi").json()
            self.assertEqual(result["status"], "REVIEW")
            self.assertIn("12,34 EUR", result["openui"])
            self.assertEqual(result["source"], "monid")

    def test_unavailable_never_falls_back_to_simulation_after_attempt(self):
        with patch("main.read_saved", return_value={"source":"unavailable","cents":None}):
            result = TestClient(app).get("/api/cases/monid").json()
            self.assertEqual(result["status"], "REVIEW")
            self.assertNotIn("12.40 EUR", result["openui"])

    def test_ordinary_browser_requests_cannot_start_paid_ocr(self):
        with patch.object(ocr,"run_once",side_effect=AssertionError("paid request")):
            api = TestClient(app)
            for path in ("/api/cases/monid","/api/cases/monid?lang=fi","/api/cases/match"):
                self.assertEqual(api.get(path).status_code,200)
            self.assertNotEqual(api.post("/api/cases/monid").status_code,200)

if __name__ == "__main__":
    unittest.main()
