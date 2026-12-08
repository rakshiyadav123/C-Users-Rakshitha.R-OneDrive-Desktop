"""Explicit, auditable risk-prioritisation rules."""
from .models import SEVERITY_POINTS

HIGH_AT, MEDIUM_AT = 5, 2

CRITERIA = (f"Points: low=1, medium=2, high=3 per finding. High if any high-severity finding exists "
            f"(e.g. duplicate bill, bill before policy start, claimed amount >10% above bill) or total >= {HIGH_AT}; "
            f"Medium if total >= {MEDIUM_AT}; otherwise Low. ML-only flags score as medium (2), so a model "
            f"alone can never make a claim High. High means 'needs prompt review', not 'fraud'.")


def prioritise(findings):
    score = sum(SEVERITY_POINTS[f.severity] for f in findings)
    any_high = any(f.severity == "high" for f in findings)
    level = "High" if (any_high or score >= HIGH_AT) else "Medium" if score >= MEDIUM_AT else "Low"
    return level, score
