"""Create FICTIONAL sample data: data/policies.csv and data/claims.csv."""
import random
from datetime import date, timedelta
import pandas as pd

random.seed(42)
N_POLICIES, N_CLAIMS = 150, 400
TYPES = ["Health", "Motor", "Property"]
BASE = {"Health": 20000, "Motor": 35000, "Property": 60000}
NAMES = ["Asha Rao", "Ravi Kumar", "Meena Iyer", "Arjun Nair", "Sita Devi",
         "Kiran Shah", "Pooja Menon", "Vikram Singh", "Divya Reddy", "Anil Das"]

# ---- policies ----
policies = []
for i in range(1, N_POLICIES + 1):
    policies.append({
        "policy_id": f"P{i:04d}",
        "holder_name": random.choice(NAMES),
        "start_date": date(2025, 1, 1) + timedelta(days=random.randint(0, 600)),
        "coverage": random.choice([100000, 250000, 500000]),
        "prior_flags": random.choices([0, 1, 2, 3], weights=[80, 12, 6, 2])[0],
    })
pol = pd.DataFrame(policies)

# ---- claims (mostly normal) ----
claims = []
for i in range(1, N_CLAIMS + 1):
    p = pol.sample(1).iloc[0]
    ctype = random.choice(TYPES)
    claims.append({
        "claim_id": f"C{i:05d}",
        "policy_id": p.policy_id,
        "claimant_name": p.holder_name,
        "claim_type": ctype,
        "amount": round(random.gauss(BASE[ctype], BASE[ctype] * 0.25)),
        "claim_date": p.start_date + timedelta(days=random.randint(35, 400)),
        "invoice_no": f"INV-{random.randint(100000, 999999)}",
        "docs_complete": True,
    })
cl = pd.DataFrame(claims)

# ---- plant some suspicious claims ----
for idx in random.sample(range(N_CLAIMS), 12):          # duplicate invoices
    cl.loc[idx, "invoice_no"] = cl.loc[(idx + 7) % N_CLAIMS, "invoice_no"]
for idx in random.sample(range(N_CLAIMS), 10):          # name mismatch
    cl.loc[idx, "claimant_name"] = "Unknown Person"
for idx in random.sample(range(N_CLAIMS), 8):           # missing documents
    cl.loc[idx, "docs_complete"] = False

# ---- the fictional demo claim from slide 9: 4.2x, 12 days, duplicate invoice ----
demo_pol = {"policy_id": "P9999", "holder_name": "Demo Customer",
            "start_date": date(2026, 9, 1), "coverage": 500000, "prior_flags": 0}
pol = pd.concat([pol, pd.DataFrame([demo_pol])], ignore_index=True)
dup_invoice = cl.loc[0, "invoice_no"]
demo_claim = {"claim_id": "C-DEMO", "policy_id": "P9999",
              "claimant_name": "Demo Customer", "claim_type": "Health",
              "amount": 84000, "claim_date": date(2026, 9, 13),   # 12 days after start
              "invoice_no": dup_invoice, "docs_complete": True}
cl = pd.concat([cl, pd.DataFrame([demo_claim])], ignore_index=True)

pol.to_csv("data/policies.csv", index=False)
cl.to_csv("data/claims.csv", index=False)
print(f"Wrote {len(pol)} policies and {len(cl)} claims to data/")
