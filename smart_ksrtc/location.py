"""Location helper. Today it uses browser latitude/longitude.
To use a real GPS receiver later, only replace how (lat, lon, accuracy) are obtained;
nearest_stop() stays the same."""
import math
import config


def haversine_km(lat1, lon1, lat2, lon2):
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def nearest_stop(stops, lat, lon, accuracy_m=None):
    best = min(stops, key=lambda s: haversine_km(lat, lon, s["latitude"], s["longitude"]))
    dist = haversine_km(lat, lon, best["latitude"], best["longitude"])
    warn = None
    if dist > config.LOCATION_MAX_STOP_DISTANCE_KM:
        warn = "location_mismatch"
    elif accuracy_m is not None and accuracy_m > config.LOCATION_MAX_ACCURACY_M:
        warn = "location_inaccurate"
    return {"stop": best, "distance_km": round(dist, 2), "warn": warn}
