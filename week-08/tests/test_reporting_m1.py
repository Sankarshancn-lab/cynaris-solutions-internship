import json
import unittest

import pandas as pd
from metricloom_reporting.groq_service import generate
from metricloom_reporting.insights import from_frame, from_industries


class ReportingTests(unittest.TestCase):
    def setUp(self):
        self.frame = pd.DataFrame({"sales": [100, 200, 300], "profit": [-10, 25, 30],
                                   "category": ["Furniture", "Technology", "Technology"],
                                   "region": ["East", "West", "West"],
                                   "order_date": ["2024-01-01", "2024-02-01", "2024-02-02"],
                                   "customer_id": ["PRIVATE-1", "PRIVATE-2", "PRIVATE-3"]})
        self.context = from_frame(self.frame, sample_verified=True)

    def test_numbers(self):
        values = {item.id: item.value for item in self.context.evidence}
        self.assertEqual(values["sales"], 600)
        self.assertEqual(values["profit"], 45)
        self.assertAlmostEqual(values["margin"], 7.5)
        self.assertEqual(values["gross_loss"], 10)
        self.assertEqual(values["peak_month"], 500)

    def test_privacy(self):
        payload = json.dumps(self.context.cloud_payload())
        self.assertNotIn("PRIVATE-1", payload)
        local = from_frame(self.frame)
        with self.assertRaises(ValueError):
            local.cloud_payload()
        report = generate(local, request_cloud=True, consent=True, api_key="fake",
                          transport=lambda *_: self.fail("Cloud called for upload"))
        self.assertEqual(report.source, "Deterministic fallback")

    def test_no_consent(self):
        result = generate(self.context, request_cloud=True, api_key="fake",
                          transport=lambda *_: self.fail("Cloud called without consent"))
        self.assertEqual(result.source, "Deterministic fallback")

    def test_valid_groq(self):
        def fake(path, key, payload=None):
            if path == "/models":
                import os

                from metricloom_reporting.groq_service import DEFAULT_MODEL
                return {"data": [{"id": os.environ.get("METRICLOOM_GROQ_MODEL", DEFAULT_MODEL)}]}
            self.assertNotIn("PRIVATE-1", json.dumps(payload))
            plan = {"overview": ["sales"], "findings": ["profit", "margin"],
                    "risks": ["gross_loss"], "implications": ["margin"]}
            return {"choices": [{"finish_reason": "stop", "message": {"content": json.dumps(plan)}}]}
        report = generate(self.context, request_cloud=True, consent=True, api_key="fake", transport=fake)
        self.assertEqual(report.source, "Groq AI-selected narrative")
        self.assertIn("600.00", report.text)

    def test_bad_model_claim(self):
        def fake(path, key, payload=None):
            if path == "/models":
                import os

                from metricloom_reporting.groq_service import DEFAULT_MODEL
                return {"data": [{"id": os.environ.get("METRICLOOM_GROQ_MODEL", DEFAULT_MODEL)}]}
            plan = {"overview": ["invented_revenue"], "findings": ["profit"],
                    "risks": [], "implications": ["margin"]}
            return {"choices": [{"finish_reason": "stop", "message": {"content": json.dumps(plan)}}]}
        report = generate(self.context, request_cloud=True, consent=True, api_key="fake", transport=fake)
        self.assertEqual(report.source, "Deterministic fallback")
        self.assertNotIn("invented_revenue", report.text)

    def test_provider_failure(self):
        def fake(*args):
            raise OSError("private error")
        report = generate(self.context, request_cloud=True, consent=True, api_key="fake", transport=fake)
        self.assertEqual(report.source, "Deterministic fallback")
        self.assertNotIn("private error", report.text)

    def test_industry(self):
        context = from_industries([("A", 3), ("B", 2)], sample_verified=True)
        values = {item.id: item.value for item in context.evidence}
        self.assertEqual(values["companies"], 5)
        self.assertEqual(values["industry_share"], 60)

    def test_nonfinite(self):
        context = from_frame(pd.DataFrame({"sales": [float("inf"), 5.0], "profit": [1.0, 2.0]}))
        self.assertEqual({item.id: item.value for item in context.evidence}["sales"], 5.0)


if __name__ == "__main__":
    unittest.main()
