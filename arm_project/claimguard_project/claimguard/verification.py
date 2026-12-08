"""Verification engine: completeness + consistency checks. Every finding cites evidence."""
import difflib
import os
from datetime import date

from .models import Finding

REQUIRED_DOC_TYPES = ("bill",)               # documents every claim must include
REQUIRED_BILL_FIELDS = ("amount", "bill_number", "date", "name")
AMOUNT_TOLERANCE = 0.01                       # 1% tolerance for rounding
NAME_SIMILARITY_MIN = 0.85
LOW_CONFIDENCE = 0.6


def _fmt(a):
    return f"₹{a:,.0f}"


def _norm(n):
    return " ".join((n or "").lower().replace(".", " ").split())


def verify(claim, docs):
    """claim: dict with claimant_name, claim_date(date), policy_start(date|None), claimed_amount."""
    findings = []
    bills = [d for d in docs if d.doc_type in ("bill", "receipt")]

    # unreadable documents
    for d in docs:
        if d.error:
            findings.append(Finding(
                "UNREADABLE_DOC", "Document could not be read", "medium",
                f"{os.path.basename(d.path)}: {d.error}",
                "Request a clearer copy or review the document manually.", "extraction"))

    # missing documents
    for t in REQUIRED_DOC_TYPES:
        if not any(d.doc_type == t for d in docs):
            findings.append(Finding(
                "MISSING_DOC", f"Missing required document: {t}", "medium",
                f"No document classified as '{t}' was submitted.",
                f"Request the original {t} from the claimant."))

    # missing fields + low-confidence extraction
    missing_total = 0
    for d in bills:
        for f in REQUIRED_BILL_FIELDS:
            if f not in d.fields:
                missing_total += 1
                findings.append(Finding(
                    "MISSING_FIELD", f"Field not found: {f}", "low",
                    f"'{f}' could not be extracted from {os.path.basename(d.path)}.",
                    "Check the original document; extraction may have failed.", "extraction"))
            elif d.confidence.get(f, 1) < LOW_CONFIDENCE:
                findings.append(Finding(
                    "LOW_CONFIDENCE", f"Low-confidence extraction: {f}", "low",
                    f"'{f}' = {d.fields[f]} from {os.path.basename(d.path)} "
                    f"(confidence {d.confidence[f]:.2f}).",
                    "Confirm this value against the original document.", "extraction", False))
    claim["_missing_fields"] = missing_total

    # amount consistency
    claimed = claim.get("claimed_amount")
    billed = sum(d.fields["amount"] for d in bills if "amount" in d.fields) if bills else None
    claim["_billed_amount"] = billed
    if claimed is not None and billed:
        diff = claimed - billed
        rel = abs(diff) / max(billed, 1)
        if rel > AMOUNT_TOLERANCE:
            if diff > 0:
                sev = "high" if rel > 0.10 else "medium"
                findings.append(Finding(
                    "AMOUNT_MISMATCH", "Claimed amount exceeds documented amount", sev,
                    f"Claim form lists {_fmt(claimed)}; extracted bill total is {_fmt(billed)} "
                    f"(difference {_fmt(diff)}, {rel:.0%}).",
                    "Verify the original bill and confirm whether the extra amount is supported "
                    "by other documents."))
            else:
                findings.append(Finding(
                    "AMOUNT_UNDER", "Claimed amount is below documented amount", "info",
                    f"Claim form lists {_fmt(claimed)}; bill total is {_fmt(billed)}.",
                    "No action normally required; confirm the claimant intended the lower amount."))

    # name consistency
    cname = _norm(claim.get("claimant_name"))
    for d in bills:
        n = d.fields.get("name")
        if n and cname:
            ratio = difflib.SequenceMatcher(None, cname, _norm(n)).ratio()
            if ratio < NAME_SIMILARITY_MIN:
                findings.append(Finding(
                    "NAME_MISMATCH", "Name differs between claim and document", "medium",
                    f"Claim: '{claim['claimant_name']}' vs {os.path.basename(d.path)}: '{n}' "
                    f"(similarity {ratio:.2f}).",
                    "Confirm identity / relationship of the patient to the policyholder."))

    # date consistency
    cdate, pstart = claim.get("claim_date"), claim.get("policy_start")
    for d in bills:
        bd = d.fields.get("date")
        if not bd:
            continue
        if cdate and bd > cdate:
            findings.append(Finding(
                "DATE_AFTER_CLAIM", "Bill dated after claim submission", "medium",
                f"Bill date {bd} is after claim date {cdate} ({os.path.basename(d.path)}).",
                "Verify the bill date; check for a typo or a back-dated claim."))
        if pstart and bd < pstart:
            findings.append(Finding(
                "BILL_BEFORE_POLICY", "Bill predates policy start", "high",
                f"Bill date {bd} is before policy start {pstart}.",
                "Check whether the expense is covered (waiting period / pre-existing)."))
    return findings
