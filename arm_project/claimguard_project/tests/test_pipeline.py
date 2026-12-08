import os, tempfile, unittest
from claimguard.anomaly import AnomalyDetector
from claimguard.assistant import ask
from claimguard.extraction import parse_fields, parse_amount
from claimguard.pipeline import Pipeline
from claimguard.sample_data import generate
from claimguard.storage import Store

DETECTOR = AnomalyDetector()


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.claims = generate(os.path.join(self.tmp, "s"))
        self.pipe = Pipeline(Store(os.path.join(self.tmp, "t.db")), DETECTOR)
        self.res = {r["claim"]["claim_id"]: r for r in self.pipe.process_batch(self.claims, os.path.join(self.tmp, "s"))}

    def codes(self, cid):
        return {f.code for f in self.res[cid]["findings"]}


class TestExtraction(unittest.TestCase):
    def test_amount_and_fields(self):
        f, c = parse_fields("Bill No: B-9\nDate: 2026-03-12\nPatient Name: A B\nTotal Amount: ₹1,25,000")
        self.assertEqual(f["amount"], 125000.0); self.assertEqual(f["bill_number"], "B-9")
        self.assertGreater(c["amount"], 0.8)
    def test_parse_amount(self):
        self.assertEqual(parse_amount("Rs. 45,000"), 45000.0)


class TestPipeline(Base):
    def test_clean_claim_is_low(self):
        self.assertEqual(self.res["CLM-001"]["claim"]["priority"], "Low")
    def test_amount_mismatch(self):
        self.assertIn("AMOUNT_MISMATCH", self.codes("CLM-002"))
        self.assertIn("₹50,000", str([f.evidence for f in self.res["CLM-002"]["findings"]]))
    def test_duplicate_bill_number(self):
        self.assertIn("DUPLICATE_BILL", self.codes("CLM-003"))
        self.assertEqual(self.res["CLM-003"]["claim"]["priority"], "High")
    def test_name_and_date(self):
        self.assertTrue({"NAME_MISMATCH", "DATE_AFTER_CLAIM"} <= self.codes("CLM-004"))
    def test_extreme_amount_flagged_by_ml(self):
        self.assertIn("ML_ANOMALY", self.codes("CLM-005"))
    def test_ml_alone_is_never_high(self):
        self.assertNotEqual(self.res["CLM-005"]["claim"]["priority"], "High")
    def test_missing_docs(self):
        self.assertIn("MISSING_DOC", self.codes("CLM-006"))
    def test_possible_duplicate(self):
        self.assertIn("POSSIBLE_DUPLICATE", self.codes("CLM-007"))
    def test_before_policy(self):
        self.assertIn("BILL_BEFORE_POLICY", self.codes("CLM-008"))
    def test_invalid_claim_does_not_stop_batch(self):
        out = self.pipe.process_batch([{"claim_id": "X"}, self.claims[0]], os.path.join(self.tmp, "s"))
        self.assertIn("error", out[0]); self.assertNotIn("error", out[1])


class TestStorageAndAssistant(Base):
    def test_search_sorted_high_first(self):
        rows = self.pipe.store.search()
        self.assertEqual(rows[0]["priority"], "High")
    def test_audit_log_and_review(self):
        s = self.pipe.store
        s.set_status("CLM-002", "cleared", "alice")
        actions = [r["action"] for r in s.audit_log("CLM-002")]
        self.assertIn("claim_received", actions); self.assertIn("status_change", actions)
    def test_assistant_grounded(self):
        s = self.pipe.store
        a = ask(s.get_claim("CLM-002"), s.get_findings("CLM-002"), "Which amounts are inconsistent?")
        self.assertIn("50,000", a); self.assertIn("45,000", a)
        a = ask(s.get_claim("CLM-001"), s.get_findings("CLM-001"), "What is missing?")
        self.assertIn("No missing", a)
    def test_detector_self_eval_reasonable(self):
        ev = DETECTOR.evaluate(); self.assertGreater(ev["recall"], 0.3); self.assertLess(ev["false_positive_rate"], 0.15)


if __name__ == "__main__":
    unittest.main()
