"""Slide 10 test cases. Run: python test_engine.py"""
import pandas as pd
from engine import build_features, add_anomaly_score, score_claim


def run(claim, pol_row=None, extra_claims=()):
    pol = pd.DataFrame([pol_row or {"policy_id": "T1", "holder_name": "A", "start_date": "2025-01-01",
                                    "coverage": 100000, "prior_flags": 0}])
    pol["start_date"] = pd.to_datetime(pol["start_date"])
    base = {"claim_id": "T", "policy_id": "T1", "claimant_name": "A", "claim_type": "Health",
            "amount": 20000, "claim_date": "2025-09-01", "invoice_no": "INV-1", "docs_complete": True}
    peers = [{**base, "claim_id": f"P{i}", "invoice_no": f"INV-P{i}", "amount": 20000} for i in range(10)]
    cl = pd.DataFrame(peers + list(extra_claims) + [{**base, **claim}])
    cl["claim_date"] = pd.to_datetime(cl["claim_date"])
    df = add_anomaly_score(build_features(pol, cl))
    return score_claim(df[df.claim_id == "T"].iloc[0])


tests = [
    ("1 Clean claim", run({}), lambda s, p, r: p == "LOW" and not r),
    ("2 Duplicate invoice", run({"invoice_no": "INV-P3"}), lambda s, p, r: any("already used" in x for x in r)),
    ("3 Large claim, soon after start", run({"amount": 90000, "claim_date": "2025-01-10"}),
     lambda s, p, r: p in ("MEDIUM", "HIGH")),
    ("4 Missing document", run({"docs_complete": False}), lambda s, p, r: any("missing" in x for x in r)),
]
for name, (s, p, r), check in tests:
    print(f"{name:35s} score={s:3d} priority={p:6s} -> {'PASS' if check(s, p, r) else 'FAIL'}")
