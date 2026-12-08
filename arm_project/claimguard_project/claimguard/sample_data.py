"""Generates synthetic sample claims and documents for demos/tests (no real personal data)."""
import json
import os

BILL = """{hospital}
Bill No: {bill_no}
Date: {date}
Patient Name: {patient}
Consultation: Rs. {part1}
Medicines: Rs. {part2}
Total Amount: Rs. {total}
"""


def _write_bill(dir_, name, **kw):
    kw["part1"], kw["part2"] = f"{kw['total'] * 0.6:,.0f}", f"{kw['total'] * 0.4:,.0f}"
    kw["total"] = f"{kw['total']:,.0f}"
    p = os.path.join(dir_, name)
    with open(p, "w", encoding="utf-8") as f:
        f.write(BILL.format(hospital=kw.pop("hospital", "City Hospital"), **kw))
    return name


def generate(out_dir="samples"):
    os.makedirs(out_dir, exist_ok=True)
    claims = []

    def add(cid, claimant, claimed, claim_date, bills, policy_start="2025-01-01", note=""):
        claims.append({"claim_id": cid, "claimant_name": claimant, "policy_number": f"POL-{cid[-3:]}",
                       "policy_start": policy_start, "claim_date": claim_date, "claimed_amount": claimed,
                       "documents": bills, "_note": note})

    add("CLM-001", "Ravi Kumar", 45000, "2026-03-15",
        [_write_bill(out_dir, "001_bill.txt", bill_no="B-1001", date="2026-03-12", patient="Ravi Kumar", total=45000)],
        note="Clean claim")
    add("CLM-002", "Anita Sharma", 50000, "2026-03-16",
        [_write_bill(out_dir, "002_bill.txt", bill_no="B-2002", date="2026-03-10", patient="Anita Sharma", total=45000)],
        note="Claimed amount 11% above bill")
    add("CLM-003", "Suresh Patel", 30000, "2026-03-17",
        [_write_bill(out_dir, "003_bill.txt", bill_no="B-1001", date="2026-03-12", patient="Suresh Patel", total=30000)],
        note="Re-uses bill number B-1001 from CLM-001")
    add("CLM-004", "Meena Iyer", 25000, "2026-03-18",
        [_write_bill(out_dir, "004_bill.txt", bill_no="B-4004", date="2026-03-20", patient="Meenakshi Raman", total=25000)],
        note="Name mismatch + bill dated after claim")
    add("CLM-005", "Karan Singh", 900000, "2026-03-19",
        [_write_bill(out_dir, "005_bill.txt", bill_no="B-5005", date="2026-03-15", patient="Karan Singh", total=900000)],
        note="Extremely high amount")
    add("CLM-006", "Priya Nair", 18000, "2026-03-20", [], note="No documents submitted")
    add("CLM-007", "Ravi Kumar", 45000, "2026-03-21",
        [_write_bill(out_dir, "007_bill.txt", bill_no="B-7777", date="2026-03-12", patient="Ravi Kumar", total=45000)],
        note="Same claimant/amount/date as CLM-001, different bill number")
    add("CLM-008", "Dev Mehta", 22000, "2026-03-22",
        [_write_bill(out_dir, "008_bill.txt", bill_no="B-8008", date="2024-12-01", patient="Dev Mehta", total=22000)],
        note="Bill predates policy start")
    with open(os.path.join(out_dir, "claims.json"), "w") as f:
        json.dump(claims, f, indent=2)
    return claims
