"""Fare rules. All values come from the settings table (demo values by default)."""
import math
import database as dbm


class FareError(Exception):
    def __init__(self, code):
        self.code = code


def calculate(db, route_id, board_id, dest_id, category, count=1):
    stops = {s["id"]: s for s in dbm.route_stops(db, route_id)}
    if dest_id not in stops:
        raise FareError("dest_not_on_route")
    if board_id not in stops:
        raise FareError("location_mismatch")
    b, d = stops[board_id], stops[dest_id]
    if d["seq"] <= b["seq"]:
        raise FareError("dest_behind")
    km = round(d["dist_km"] - b["dist_km"], 1)
    s = dbm.get_settings(db)
    base = max(float(s["min_fare"]), km * float(s["rate_per_km"]))
    base = math.ceil(base)
    pct = 0.0
    if category == "student":
        pct = float(s["student_concession_pct"])
    elif category == "senior":
        pct = float(s["senior_concession_pct"])
    per_person = math.ceil(base * (1 - pct / 100.0))
    count = 1 if category != "normal" else max(1, min(int(count), 10))
    return {"distance_km": km, "base_fare": base, "concession_pct": pct,
            "per_person": per_person, "count": count, "total": per_person * count}
