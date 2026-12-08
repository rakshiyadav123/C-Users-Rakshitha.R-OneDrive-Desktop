"""Duplicate-submission checks against previously stored claims."""
from datetime import date

from .models import Finding


def check_duplicates(store, claim):
    findings, cid = [], claim["claim_id"]
    bn, billed = claim.get("_bill_number"), claim.get("_billed_amount")

    if bn:
        for m in store.bill_number_matches(bn, cid):
            findings.append(Finding(
                "DUPLICATE_BILL", "Same bill number used in another claim", "high",
                f"Bill number {bn} also appears in claim {m['claim_id']} (claimant {m['claimant']}).",
                "Compare both submissions; confirm the bill was not claimed twice.", "duplicate"))

    already = {f.evidence for f in findings}
    for m in store.prior_claims(claim["claimant_name"], cid):
        same_amt = billed and m["billed_amount"] and abs(m["billed_amount"] - billed) < 1
        same_bill_date = m["bill_date"] and m["bill_date"] == str(claim.get("_bill_date") or "")
        if same_amt and same_bill_date and m["bill_number"] != bn:
            findings.append(Finding(
                "POSSIBLE_DUPLICATE", "Same claimant, amount and bill date as earlier claim", "high",
                f"Claim {m['claim_id']} has the same claimant, billed amount (₹{billed:,.0f}) and "
                f"bill date ({m['bill_date']}) but a different bill number.",
                "Check whether this is a re-issued or altered bill for the same treatment.", "duplicate"))
    return findings
