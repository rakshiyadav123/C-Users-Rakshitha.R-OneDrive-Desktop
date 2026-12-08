"""Reliable, explicit pipeline: submission -> extraction -> verification -> duplicates -> ML -> risk -> report."""
import os
from datetime import date

from .anomaly import AnomalyDetector
from .duplicates import check_duplicates
from .extraction import parse_date, process_document
from .models import Finding
from .report import build_report
from .risk import prioritise
from .storage import Store
from .verification import verify

REQUIRED_CLAIM_KEYS = ("claim_id", "claimant_name", "claimed_amount", "claim_date")


class Pipeline:
    def __init__(self, store=None, detector=None):
        self.store = store or Store()
        self.detector = detector or AnomalyDetector()

    def _normalise(self, raw, base_dir="."):
        missing = [k for k in REQUIRED_CLAIM_KEYS if raw.get(k) in (None, "")]
        if missing:
            raise ValueError(f"Claim is missing required fields: {missing}")
        c = dict(raw)
        c["claim_date"] = parse_date(str(raw["claim_date"])) or date.fromisoformat(str(raw["claim_date"]))
        c["policy_start"] = parse_date(str(raw["policy_start"])) if raw.get("policy_start") else None
        c["claimed_amount"] = float(raw["claimed_amount"])
        c["documents"] = [p if os.path.isabs(p) else os.path.join(base_dir, p) for p in raw.get("documents", [])]
        return c

    def _history_features(self, claim):
        prior = self.store.prior_claims(claim["claimant_name"], claim["claim_id"])
        dates = sorted(d for d in (parse_date(p["claim_date"]) for p in prior) if d and d < claim["claim_date"])
        recent = [d for d in dates if (claim["claim_date"] - d).days <= 365]
        claim["_claims_365d"] = len(recent)
        claim["_days_since_last"] = min((claim["claim_date"] - dates[-1]).days, 365) if dates else 365

    def process(self, raw, base_dir="."):
        claim = self._normalise(raw, base_dir)
        cid, log = claim["claim_id"], self.store.log
        log("claim_received", cid, f"{len(claim['documents'])} documents")

        docs = [process_document(p) for p in claim["documents"]]
        log("documents_extracted", cid, ", ".join(f"{os.path.basename(d.path)}:{d.method}" for d in docs))

        bills = [d for d in docs if d.doc_type in ("bill", "receipt") and d.fields]
        if bills:
            claim["_bill_number"] = bills[0].fields.get("bill_number")
            claim["_bill_date"] = bills[0].fields.get("date")

        findings = verify(claim, docs)
        log("verification_done", cid, f"{len(findings)} findings")

        findings += check_duplicates(self.store, claim)
        self._history_features(claim)
        claim["_missing_fields"] = claim.get("_missing_fields", 0)
        findings += self.detector.findings(claim)
        log("analysis_done", cid, f"{len(findings)} total findings")

        claim["priority"], claim["score"] = prioritise(findings)
        report = build_report(claim, docs, findings, claim["priority"], claim["score"])
        self.store.save_case(claim, findings, report)
        log("sent_for_review", cid, f"priority={claim['priority']}")
        return {"claim": claim, "docs": docs, "findings": findings, "report": report}

    def process_batch(self, claims, base_dir="."):
        out = []
        for c in claims:
            try:
                out.append(self.process(c, base_dir))
            except Exception as e:      # one bad claim must not stop the batch
                self.store.log("processing_error", str(c.get("claim_id", "?")), str(e))
                out.append({"error": str(e), "claim_id": c.get("claim_id")})
        return out
