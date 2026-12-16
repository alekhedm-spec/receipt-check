import unittest
from datetime import date
from fastapi.testclient import TestClient
from main import app
from receipt import Reading, decide

class ReceiptTests(unittest.TestCase):
    def setUp(self):
        self.api = TestClient(app)

    def test_conflict_requires_review(self):
        r = self.api.get("/api/cases/conflict")
        self.assertEqual(r.status_code, 200)
        d = r.json()
        self.assertEqual(d["status"], "REVIEW")
        self.assertIn("10.00 EUR", d["openui"])
        self.assertIn("12.40 EUR", d["openui"])
        self.assertTrue(d["openui"].startswith("root = ReceiptDecision("))

    def test_matching_readings_create_only_a_draft_decision(self):
        self.assertEqual(self.api.get("/api/cases/match").json()["status"], "DRAFT_READY")

    def test_duplicate_prevents_a_new_row(self):
        self.assertEqual(self.api.get("/api/cases/duplicate").json()["status"], "NO_NEW_ROW")

    def test_missing_total_requires_review(self):
        d = date(2026, 12, 16)
        self.assertEqual(decide(Reading(d,"EUR",None), Reading(d,"EUR",1240)).code,"REVIEW")

    def test_unknown_case_is_not_evaluated(self):
        self.assertEqual(self.api.get("/api/cases/unknown").status_code, 404)

    def test_both_languages_keep_the_same_decision(self):
        for case in ("conflict", "match", "duplicate"):
            en = self.api.get(f"/api/cases/{case}?lang=en").json()
            fi = self.api.get(f"/api/cases/{case}?lang=fi").json()
            self.assertEqual(en["status"], fi["status"])
            self.assertNotEqual(en["openui"], fi["openui"])
            self.assertTrue(fi["openui"].endswith(', "fi")'))
        self.assertIn("10,00 EUR", self.api.get("/api/cases/conflict?lang=fi").json()["openui"])
        self.assertEqual(self.api.get("/api/cases/conflict?lang=sv").status_code, 422)
