"""Verification + rule engine + anomaly model + explanations."""
import pandas as pd
from sklearn.ensemble import IsolationForest

# ---- illustrative weights (placeholders, to be tuned and tested) ----
W_AMOUNT, W_TIMING, W_DUP, W_MISMATCH, W_HISTORY = 30, 20, 25, 15, 10
HIGH_AT, MEDIUM_AT = 60, 30


def load_data(path="data"):
    pol = pd.read_csv(f"{path}/policies.csv", parse_dates=["start_date"])
    cl = pd.read_csv(f"{path}/claims.csv", parse_dates=["claim_date"])
    return pol, cl


def build_features(pol, cl):
    """Verification step: join policy data and compute model inputs."""
    df = cl.merge(pol, on="policy_id", how="left")
    # average of OTHER claims of the same type (peer average)
    grp = df.groupby("claim_type")["amount"]
    df["peer_avg"] = (grp.transform("sum") - df["amount"]) / (grp.transform("count") - 1)
    df["amount_ratio"] = df["amount"] / df["peer_avg"]
    df["days_since_start"] = (df["claim_date"] - df["start_date"]).dt.days
    df["duplicate_invoice"] = df.duplicated("invoice_no", keep="first")
    df["document_mismatch"] = (df["claimant_name"] != df["holder_name"]) | (
        df["days_since_start"] < 0)
    return df


def add_anomaly_score(df):
    """Unsupervised model: needs no labelled claims."""
    X = df[["amount_ratio", "days_since_start", "prior_flags"]].fillna(0)
    model = IsolationForest(contamination=0.05, random_state=42).fit(X)
    # higher = more unusual, scaled roughly to 0..1
    raw = -model.score_samples(X)
    span = raw.max() - raw.min()
    df["anomaly_score"] = ((raw - raw.min()) / span).round(2) if span > 0 else 0.0
    return df


def score_claim(row):
    """Apply the rules from slide 7. Returns (score, priority, reasons)."""
    score, reasons = 0, []
    if row.amount_ratio > 3:
        score += W_AMOUNT
        reasons.append(f"Amount is {row.amount_ratio:.1f}x similar claims (+{W_AMOUNT})")
    if row.days_since_start < 30:
        score += W_TIMING
        reasons.append(f"Claim made {int(row.days_since_start)} days after policy start (+{W_TIMING})")
    if row.duplicate_invoice:
        score += W_DUP
        reasons.append(f"Invoice {row.invoice_no} already used in an earlier claim (+{W_DUP})")
    if row.document_mismatch:
        score += W_MISMATCH
        reasons.append(f"Name or dates differ from policy records (+{W_MISMATCH})")
    if row.prior_flags >= 2:
        score += W_HISTORY
        reasons.append(f"{int(row.prior_flags)} earlier flagged claims on this policy (+{W_HISTORY})")

    priority = "HIGH" if score >= HIGH_AT else "MEDIUM" if score >= MEDIUM_AT else "LOW"
    if not row.docs_complete:
        reasons.append("Required document missing: request more information")
    return score, priority, reasons


def score_all(path="data"):
    pol, cl = load_data(path)
    df = add_anomaly_score(build_features(pol, cl))
    out = df.apply(score_claim, axis=1, result_type="expand")
    df["risk_score"], df["priority"], df["reasons"] = out[0], out[1], out[2]
    df["needs_info"] = ~df["docs_complete"]
    return df.sort_values(["risk_score", "anomaly_score"], ascending=False).reset_index(drop=True)


if __name__ == "__main__":
    res = score_all()
    print(res[["claim_id", "amount", "risk_score", "priority", "anomaly_score"]].head(10))
    print("\nPriority counts:\n", res["priority"].value_counts())
    demo = res[res.claim_id == "C-DEMO"].iloc[0]
    print("\nDEMO CLAIM:", demo.risk_score, demo.priority)
    for r in demo.reasons:
        print(" -", r)
