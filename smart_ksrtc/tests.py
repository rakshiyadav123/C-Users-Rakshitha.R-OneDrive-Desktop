"""Automatic tests. Run:  python tests.py
Uses a temporary database, so your real data is not touched.
Browser-only features (camera, microphone, location, printing) are listed at the end as MANUAL tests.
Face tests replace the face *detector* with a simple stand-in (no real face photo is available in a script);
the matching, retry and booking logic are tested for real."""
import base64, os, sys, tempfile, datetime
import numpy as np, cv2
import config
tmp = tempfile.mkdtemp()
config.DB_PATH = os.path.join(tmp, "t.db"); config.FACE_DIR = os.path.join(tmp, "faces")
config.QR_DIR = os.path.join(tmp, "qr"); config.TICKET_DIR = os.path.join(tmp, "tk")
import app as A, face_verification as fv, voice as vc, database as dbm, qr_verification as qrv

def fake_extract(img):
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    return cv2.GaussianBlur(cv2.equalizeHist(cv2.resize(g, (100, 100))), (3, 3), 0)
fv.extract_face = fake_extract

def person(seed, noise=0):
    rng = np.random.RandomState(seed)
    base = cv2.GaussianBlur((rng.rand(120, 120) * 255).astype(np.uint8), (0, 0), 6)
    base = cv2.normalize(base, None, 0, 255, cv2.NORM_MINMAX)
    if noise:
        base = np.clip(base + np.random.RandomState(seed + 99).randn(120, 120) * noise, 0, 255).astype(np.uint8)
    img = cv2.cvtColor(base, cv2.COLOR_GRAY2BGR)
    return "data:image/jpeg;base64," + base64.b64encode(cv2.imencode(".jpg", img)[1]).decode()

results = []
def check(name, cond):
    results.append((name, bool(cond))); print(("PASS  " if cond else "FAIL  ") + name)

c = A.app.test_client()
J = lambda r: r.get_json()
BUS1, BUS2 = 1, 2
ids = {s["name_en"]: s["id"] for s in J(c.get("/api/buses"))[0]["stops"]}
M, Y, S, MY = ids["Mandya"], ids["Yeliyur"], ids["Srirangapatna"], ids["Mysuru"]
book = lambda **k: J(c.post("/api/book", json=dict(dict(bus_id=BUS1, category="normal", board_stop_id=M, dest_stop_id=MY, count=1, payment_method="cash"), **k)))

# admin login + face registration for STU001 and STU004
check("Admin login works", c.post("/admin/login", data={"username": "admin", "password": "admin123"}).status_code == 302)
check("Admin dashboard needs login (other client)", A.app.test_client().get("/api/admin/data").status_code == 401)
for i in range(3):
    c.post("/api/admin/face/STU001", json={"image": person(1, noise=3 + i)})
    c.post("/api/admin/face/STU004", json={"image": person(1, noise=4 + i)})
check("Face samples registered (3 for STU001)", len(fv.list_samples("STU001")) == 3)

# 1 normal booking, 19 cash
r = book(count=2)
check("1/19 Normal booking with cash + ticket made", r["ok"] and r["ticket_no"].startswith("KT"))
tno = r["ticket_no"]
# fare: 45 km * 1.5 = 67.5 -> 68 each, x2
check("Fare calculation (45 km, 2 tickets = Rs 136)", J(c.post("/api/fare", json=dict(bus_id=BUS1, category="normal", board_stop_id=M, dest_stop_id=MY, count=2)))["total"] == 136)
check("Minimum fare applies (short trip)", J(c.post("/api/fare", json=dict(bus_id=BUS1, category="normal", board_stop_id=S, dest_stop_id=MY)))["total"] >= 5)
# 20 UPI + payment failure
check("20 Demo UPI payment", book(payment_method="upi")["ok"])
r = book(payment_method="upi", simulate_fail=True)
check("Payment failure handled (no ticket)", (not r["ok"]) and r["code"] == "payment_failed")
# 21/22 ticket pages
t = c.get("/ticket/" + tno)
check("21 Ticket page shows fields + QR", t.status_code == 200 and b"KSRTC-101" in t.data and b"Mandya" in t.data and b"qr.png" in t.data)
check("22 Print layouts 58mm and 80mm present", b"w58" in t.data and b"w80" in t.data and b"window.print" in t.data)
check("Ticket QR image served", c.get("/ticket/%s/qr.png" % tno).data[:4] == b"\x89PNG")
check("Ticket download works", b"Ticket No" in c.get("/ticket/%s/download" % tno).data)

# routes / destinations
check("12 Valid intermediate stop", book(dest_stop_id=Y)["ok"])
r = J(c.post("/api/fare", json=dict(bus_id=BUS1, category="normal", board_stop_id=MY, dest_stop_id=M)))
check("Destination behind boarding rejected", r["code"] == "dest_behind")
r = J(c.post("/api/voice", json={"bus_id": BUS1, "text": "ಮೈಸೂರಿಗೆ ಒಂದು ಟಿಕೆಟ್ ಕೊಡಿ"}))
check("16 Kannada voice command", r["ok"] and r["stop"]["name_en"] == "Mysuru" and r["count"] == 1)
r = J(c.post("/api/voice", json={"bus_id": BUS1, "text": "I need one ticket to Mysuru."}))
check("17 English voice command", r["ok"] and r["stop"]["name_en"] == "Mysuru" and r["count"] == 1)
r = J(c.post("/api/voice", json={"bus_id": BUS1, "text": "Mysuru ge one ticket kodi"}))
check("18a Mixed command (Mysuru ge one ticket kodi)", r["ok"] and r["stop"]["name_en"] == "Mysuru")
r = J(c.post("/api/voice", json={"bus_id": BUS1, "texts": ["Yeliyur ge two tickets kodi"]}))
check("18b Mixed command (Yeliyur, 2 tickets)", r["ok"] and r["stop"]["name_en"] == "Yeliyur" and r["count"] == 2)
r = J(c.post("/api/voice", json={"bus_id": BUS1, "text": "ಎರಡು ಟಿಕೆಟ್ ಶ್ರೀರಂಗಪಟ್ಟಣಕ್ಕೆ"}))
check("Kannada count word (ಎರಡು) + Srirangapatna", r["ok"] and r["count"] == 2 and r["stop"]["name_en"] == "Srirangapatna")
r = J(c.post("/api/voice", json={"bus_id": BUS1, "text": "one ticket to Bengaluru"}))
check("13 Invalid destination (not found)", (not r["ok"]) and r["code"] == "dest_not_found")
db = dbm.get_db()
db.execute("INSERT INTO stops(name_en,name_kn,aliases,latitude,longitude) VALUES('Hassan','ಹಾಸನ','hassan',13.0,76.1)"); db.commit()
r = J(c.post("/api/voice", json={"bus_id": BUS1, "text": "one ticket to Hassan"}))
check("11 Destination not on this bus route", (not r["ok"]) and r["code"] == "dest_not_on_route")
r = book(dest_stop_id=db.execute("SELECT id FROM stops WHERE name_en='Hassan'").fetchone()["id"])
check("Booking to a stop outside the route rejected", (not r["ok"]) and r["code"] == "dest_not_on_route")

# location
r = J(c.post("/api/location", json=dict(bus_id=BUS1, lat=12.5220, lon=76.8950, accuracy=30)))
check("Location: nearest stop = Mandya", r["ok"] and r["stop"]["name_en"] == "Mandya" and r["warn"] is None)
r = J(c.post("/api/location", json=dict(bus_id=BUS1, lat=12.4250, lon=76.6950, accuracy=3000)))
check("Location inaccurate warning", r["warn"] == "location_inaccurate")
r = J(c.post("/api/location", json=dict(bus_id=BUS1, lat=13.9, lon=75.5, accuracy=20)))
check("15 Location mismatch (far from all stops)", r["warn"] == "location_mismatch")

# QR
sq = lambda sid: base64.b64encode(open(os.path.join(config.QR_DIR, sid + ".png"), "rb").read()).decode()
r = J(c.post("/api/student/scan", json=dict(bus_id=BUS1, image=sq("STU001"))))
check("4 Valid QR (decoded from camera-style image)", r["ok"] and r["student_id"] == "STU001")
blank = base64.b64encode(cv2.imencode(".png", np.full((200, 200, 3), 255, np.uint8))[1]).decode()
check("5 Invalid QR (blank image)", J(c.post("/api/student/scan", json=dict(bus_id=BUS1, image=blank)))["code"] == "invalid_qr")
check("5b Invalid QR (wrong text)", J(c.post("/api/student/scan", json=dict(bus_id=BUS1, code="HELLO")))["code"] == "invalid_qr")
check("6 Expired pass", J(c.post("/api/student/scan", json=dict(bus_id=BUS1, code="KSRTC-STU:STU002")))["code"] == "pass_expired")
check("7 Inactive pass", J(c.post("/api/student/scan", json=dict(bus_id=BUS1, code="KSRTC-STU:STU003")))["code"] == "pass_inactive")
check("Unknown student ID", J(c.post("/api/student/scan", json=dict(bus_id=BUS1, code="KSRTC-STU:NOPE")))["code"] == "pass_not_found")
check("11b Incorrect route for pass (bus KSRTC-102)", J(c.post("/api/student/scan", json=dict(bus_id=BUS2, code="KSRTC-STU:STU001")))["code"] == "wrong_route")

# student flow + face
check("Student booking blocked before verification", book(category="student")["code"] == "not_verified")
c.post("/api/student/scan", json=dict(bus_id=BUS1, code="KSRTC-STU:STU001"))
check("Student booking blocked before face check", book(category="student")["code"] == "not_verified")
r = J(c.post("/api/face/verify", json={"image": person(2)}))
check("9 Face mismatch", (not r["ok"]) and r["code"] == "face_mismatch")
check("Face retries are limited", all(not J(c.post("/api/face/verify", json={"image": person(3 + i)}))["ok"] for i in range(2))
      and J(c.post("/api/face/verify", json={"image": person(1)}))["code"] == "face_retries")
c.post("/api/student/scan", json=dict(bus_id=BUS1, code="KSRTC-STU:STU001"))     # new attempt resets tries
r = J(c.post("/api/face/verify", json={"image": person(1, noise=6)}))
check("8 Face match", r["ok"] and r["score"] >= config.FACE_THRESHOLD)
r = book(category="student")
check("2/10 Student booking approved, 50% concession (Rs 34)", r["ok"] and b"Rs 34" in c.get("/ticket/%s/download" % r["ticket_no"]).data)
check("Session cleared after student booking", book(category="student")["code"] == "not_verified")
c.post("/api/student/scan", json=dict(bus_id=BUS1, code="KSRTC-STU:STU004"))
J(c.post("/api/face/verify", json={"image": person(1, noise=5)}))
r = book(category="student")
check("Student stop outside permitted range rejected (STU004 to Mysuru)", (not r["ok"]) and r["code"] == "stop_not_permitted")
c.post("/api/student/scan", json=dict(bus_id=BUS1, code="KSRTC-STU:STU002"))
check("Expired student cannot book even by calling API directly", book(category="student")["code"] == "not_verified")

# senior
check("Senior booking needs pass", book(category="senior")["code"] == "not_verified")
check("Senior expired pass", J(c.post("/api/senior/verify", json={"pass_id": "SEN002"}))["code"] == "pass_expired")
check("Senior inactive pass", J(c.post("/api/senior/verify", json={"pass_id": "SEN003"}))["code"] == "pass_inactive")
check("Senior valid pass", J(c.post("/api/senior/verify", json={"pass_id": "sen001"}))["ok"])
r = book(category="senior", payment_method="upi")
check("3 Senior booking with concession (Rs 34)", r["ok"] and b"Rs 34" in c.get("/ticket/%s/download" % r["ticket_no"]).data)

# admin dashboard numbers + CRUD
d = J(c.get("/api/admin/data"))
check("Admin stats count tickets/revenue/failed logs", d["stats"]["total"] == 5 and d["stats"]["revenue"] > 0 and d["stats"]["failed"] > 0 and d["stats"]["student"] == 1 and d["stats"]["senior"] == 1)
check("Admin: add bus", J(c.post("/api/admin/bus", json=dict(bus_id="KSRTC-103", bus_number="KA-00", route_id=1)))["ok"])
check("Admin: duplicate bus rejected", not J(c.post("/api/admin/bus", json=dict(bus_id="KSRTC-103", bus_number="KA-00", route_id=1)))["ok"])
check("Admin: add route with sequence", J(c.post("/api/admin/route", json=dict(name="Test route", stops=[dict(stop_id=M, dist_km=0), dict(stop_id=S, dist_km=30)])))["ok"])
check("Admin: bad route distances rejected", not J(c.post("/api/admin/route", json=dict(name="Bad", stops=[dict(stop_id=M, dist_km=0), dict(stop_id=S, dist_km=-5)])))["ok"])
check("Admin: change fare config", J(c.post("/api/admin/settings", json=dict(rate_per_km="2")))["ok"] and J(c.post("/api/fare", json=dict(bus_id=BUS1, category="normal", board_stop_id=M, dest_stop_id=MY)))["total"] == 90)
check("Admin: add student pass makes QR", J(c.post("/api/admin/student", json=dict(student_id="STU900", name="X", route_id=1, source_stop_id=M, dest_stop_id=MY, valid_from="2025-01-01", valid_to="2099-01-01")))["ok"] and os.path.exists(os.path.join(config.QR_DIR, "STU900.png")))
check("Admin: delete bus with tickets = soft delete", J(c.delete("/api/admin/bus/1"))["ok"] and not J(c.get("/api/buses"))[0]["id"] == 1)

passed = sum(ok for _, ok in results)
print("\n%d of %d automatic tests passed" % (passed, len(results)))
print("\nMANUAL browser tests (need camera/mic/location/printer): 14 location permission denied, microphone permission denied,\ncamera unavailable, real face match with your face, Kannada speech recognition, printing (see README).")
sys.exit(0 if passed == len(results) else 1)
