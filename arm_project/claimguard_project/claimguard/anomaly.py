"""ML anomaly detection (Isolation Forest) with per-feature explanations.

An anomaly is NOT fraud. The model only says "unusual compared with the reference data".
"""
import numpy as np
from sklearn.ensemble import IsolationForest

from .models import Finding

FEATURES = ["log_claimed", "log_billed", "gap_ratio", "missing_fields", "claims_365d", "days_since_last"]
LABELS = {
    "log_claimed": "claimed amount", "log_billed": "billed amount",
    "gap_ratio": "gap between claimed and billed amounts", "missing_fields": "number of missing fields",
    "claims_365d": "claims in the last 365 days", "days_since_last": "days since previous claim",
}


def make_reference_data(n=1500, seed=42):
    """Synthetic reference population. Replace with real, de-identified history in production."""
    rng = np.random.default_rng(seed)
    billed = rng.lognormal(mean=10.0, sigma=0.7, size=n)          # median ~ ₹22,000
    claimed = billed * (1 + rng.normal(0, 0.003, n).clip(-0.01, 0.01))
    return np.column_stack([
        np.log1p(claimed), np.log1p(billed),
        np.abs(claimed - billed) / np.maximum(billed, 1),
        rng.choice([0, 1], n, p=[0.93, 0.07]),
        rng.poisson(0.6, n).clip(0, 3),
        rng.uniform(40, 365, n),
    ])


def build_features(claim):
    claimed = claim.get("claimed_amount") or 0.0
    billed = claim.get("_billed_amount") or claimed
    return np.array([
        np.log1p(claimed), np.log1p(billed), abs(claimed - billed) / max(billed, 1),
        claim.get("_missing_fields", 0), claim.get("_claims_365d", 0), claim.get("_days_since_last", 365),
    ], dtype=float)


class AnomalyDetector:
    def __init__(self, X=None, contamination=0.05, seed=42):
        self.X = make_reference_data() if X is None else np.asarray(X)
        self.model = IsolationForest(n_estimators=300, contamination=contamination, random_state=seed).fit(self.X)
        self.mean, self.std = self.X.mean(0), self.X.std(0) + 1e-9

    def score(self, claim):
        x = build_features(claim).reshape(1, -1)
        return self.model.predict(x)[0] == -1, float(-self.model.score_samples(x)[0]), x[0]

    def evaluate(self, n_normal=300, n_anom=60, seed=7):
        """Self-test on SYNTHETIC injected anomalies. Not evidence of real-world accuracy."""
        rng = np.random.default_rng(seed)
        normal = make_reference_data(n_normal, seed=seed + 1)
        anom = make_reference_data(n_anom, seed=seed + 2)
        pick = rng.integers(0, 3, n_anom)
        anom[pick == 0, 0:2] += 2.0                        # ~7x higher amounts
        anom[pick == 1, 2] = rng.uniform(0.15, 0.6, (pick == 1).sum())   # large gap
        anom[pick == 2, 4] = rng.integers(6, 12, (pick == 2).sum())      # many claims
        tp = int((self.model.predict(anom) == -1).sum())
        fp = int((self.model.predict(normal) == -1).sum())
        return {"recall": tp / n_anom, "false_positive_rate": fp / n_normal,
                "precision": tp / max(tp + fp, 1), "note": "synthetic data only"}

    def findings(self, claim):
        flagged, s, x = self.score(claim)
        if not flagged:
            return []
        z = (x - self.mean) / self.std
        drivers = [f"{LABELS[FEATURES[i]]} (z={z[i]:+.1f})" for i in np.argsort(-np.abs(z))[:2] if abs(z[i]) > 2]
        why = "; ".join(drivers) or "combination of features"
        return [Finding(
            "ML_ANOMALY", "Statistically unusual claim profile", "medium",
            f"Isolation Forest anomaly score {s:.2f} (higher = more unusual). Main drivers: {why}. "
            f"This is a model output relative to reference data, not an established fact.",
            "Treat as a prompt for review, not evidence of fraud. Check the drivers listed above.",
            "ml", verified_fact=False)]
