"""SQLite database: tables, helper functions and demo data."""
import os, sqlite3, datetime
from flask import g, has_request_context
from werkzeug.security import generate_password_hash
import config

SCHEMA = """
PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS admin_users(
  id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS stops(
  id INTEGER PRIMARY KEY, name_en TEXT NOT NULL UNIQUE, name_kn TEXT DEFAULT '',
  aliases TEXT DEFAULT '', latitude REAL NOT NULL, longitude REAL NOT NULL);
CREATE TABLE IF NOT EXISTS routes(
  id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE);
CREATE TABLE IF NOT EXISTS route_stops(
  id INTEGER PRIMARY KEY,
  route_id INTEGER NOT NULL REFERENCES routes(id) ON DELETE CASCADE,
  stop_id INTEGER NOT NULL REFERENCES stops(id),
  seq INTEGER NOT NULL, dist_km REAL NOT NULL DEFAULT 0,
  UNIQUE(route_id, stop_id), UNIQUE(route_id, seq));
CREATE TABLE IF NOT EXISTS buses(
  id INTEGER PRIMARY KEY, bus_id TEXT UNIQUE NOT NULL, bus_number TEXT NOT NULL,
  route_id INTEGER REFERENCES routes(id), active INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS student_passes(
  student_id TEXT PRIMARY KEY, name TEXT NOT NULL,
  route_id INTEGER NOT NULL REFERENCES routes(id),
  source_stop_id INTEGER NOT NULL REFERENCES stops(id),
  dest_stop_id INTEGER NOT NULL REFERENCES stops(id),
  valid_from TEXT NOT NULL, valid_to TEXT NOT NULL,
  active INTEGER NOT NULL DEFAULT 1, face_registered INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS senior_passes(
  pass_id TEXT PRIMARY KEY, name TEXT NOT NULL,
  valid_from TEXT NOT NULL, valid_to TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS face_records(
  id INTEGER PRIMARY KEY,
  student_id TEXT NOT NULL REFERENCES student_passes(student_id) ON DELETE CASCADE,
  sample_path TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS tickets(
  id INTEGER PRIMARY KEY, ticket_no TEXT UNIQUE NOT NULL,
  bus_row_id INTEGER NOT NULL REFERENCES buses(id),
  category TEXT NOT NULL CHECK(category IN ('normal','student','senior')),
  passenger_ref TEXT, passengers INTEGER NOT NULL DEFAULT 1,
  board_stop_id INTEGER NOT NULL REFERENCES stops(id),
  dest_stop_id INTEGER NOT NULL REFERENCES stops(id),
  distance_km REAL NOT NULL, fare REAL NOT NULL,
  payment_status TEXT NOT NULL, pass_status TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS payments(
  id INTEGER PRIMARY KEY, ticket_id INTEGER REFERENCES tickets(id),
  method TEXT NOT NULL, amount REAL NOT NULL, status TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS verification_logs(
  id INTEGER PRIMARY KEY, kind TEXT NOT NULL, ref_id TEXT,
  result TEXT NOT NULL, reason TEXT, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""


def now():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def today():
    return datetime.date.today().isoformat()


def _connect():
    os.makedirs(os.path.dirname(config.DB_PATH), exist_ok=True)
    db = sqlite3.connect(config.DB_PATH, timeout=10)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    return db


def get_db():
    """One connection per web request (closed automatically); a plain connection elsewhere."""
    if has_request_context():
        if "db" not in g:
            g.db = _connect()
        return g.db
    return _connect()


def close_db(exc=None):
    db = g.pop("db", None)
    if db is not None:
        if exc:
            db.rollback()
        db.close()


def log_verification(db, kind, ref_id, result, reason=""):
    db.execute("INSERT INTO verification_logs(kind,ref_id,result,reason,created_at) VALUES(?,?,?,?,?)",
               (kind, ref_id, result, reason, now()))
    db.commit()


def get_settings(db):
    s = dict(config.DEFAULT_SETTINGS)
    for r in db.execute("SELECT key,value FROM settings"):
        s[r["key"]] = r["value"]
    return s


def route_stops(db, route_id):
    rows = db.execute(
        "SELECT s.id, s.name_en, s.name_kn, s.aliases, s.latitude, s.longitude, rs.seq, rs.dist_km "
        "FROM route_stops rs JOIN stops s ON s.id=rs.stop_id WHERE rs.route_id=? ORDER BY rs.seq",
        (route_id,)).fetchall()
    return [dict(r) for r in rows]


def init_db(seed=True):
    for d in (config.FACE_DIR, config.QR_DIR, config.TICKET_DIR):
        os.makedirs(d, exist_ok=True)
    db = get_db()
    db.executescript(SCHEMA)
    if not db.execute("SELECT 1 FROM admin_users").fetchone():
        db.execute("INSERT INTO admin_users(username,password_hash) VALUES(?,?)",
                   ("admin", generate_password_hash("admin123")))
    if seed and not db.execute("SELECT 1 FROM buses").fetchone():
        _seed(db)
    db.commit()
    db.close()


def _seed(db):
    # DEMO coordinates and distances. Admin should correct them for real use.
    stops = [
        ("Mandya", "ಮಂಡ್ಯ", "mandya,mandyaa", 12.5218, 76.8951),
        ("Yeliyur", "ಯಳಿಯೂರು", "yeliyur,yeliyoor,eliyur,yaliyur,ಯಳಿಯೂರ", 12.4500, 76.7600),
        ("Srirangapatna", "ಶ್ರೀರಂಗಪಟ್ಟಣ", "srirangapatna,srirangapattana,seringapatam,sriranga", 12.4244, 76.6944),
        ("Mysuru", "ಮೈಸೂರು", "mysuru,mysore,mysooru,maisuru,maisooru", 12.2958, 76.6394),
    ]
    for s in stops:
        db.execute("INSERT INTO stops(name_en,name_kn,aliases,latitude,longitude) VALUES(?,?,?,?,?)", s)
    ids = {r["name_en"]: r["id"] for r in db.execute("SELECT id,name_en FROM stops")}
    db.execute("INSERT INTO routes(name) VALUES('Mandya - Mysuru')")
    db.execute("INSERT INTO routes(name) VALUES('Mysuru - Mandya')")
    order = ["Mandya", "Yeliyur", "Srirangapatna", "Mysuru"]
    dist = [0, 18, 28, 45]
    for i, n in enumerate(order):
        db.execute("INSERT INTO route_stops(route_id,stop_id,seq,dist_km) VALUES(1,?,?,?)", (ids[n], i + 1, dist[i]))
    for i, n in enumerate(reversed(order)):
        db.execute("INSERT INTO route_stops(route_id,stop_id,seq,dist_km) VALUES(2,?,?,?)", (ids[n], i + 1, [0, 17, 27, 45][i]))
    db.execute("INSERT INTO buses(bus_id,bus_number,route_id) VALUES('KSRTC-101','KA-11-F-0101',1)")
    db.execute("INSERT INTO buses(bus_id,bus_number,route_id) VALUES('KSRTC-102','KA-11-F-0102',2)")
    d = datetime.date.today()
    ok_from, ok_to = (d - datetime.timedelta(days=30)).isoformat(), (d + datetime.timedelta(days=335)).isoformat()
    old_from, old_to = (d - datetime.timedelta(days=400)).isoformat(), (d - datetime.timedelta(days=1)).isoformat()
    M, MY = ids["Mandya"], ids["Mysuru"]
    students = [
        ("STU001", "Test Student One", 1, M, MY, ok_from, ok_to, 1),
        ("STU002", "Test Student Expired", 1, M, MY, old_from, old_to, 1),
        ("STU003", "Test Student Inactive", 1, M, MY, ok_from, ok_to, 0),
        ("STU004", "Test Student Short Pass", 1, M, ids["Yeliyur"], ok_from, ok_to, 1),
    ]
    for s in students:
        db.execute("INSERT INTO student_passes(student_id,name,route_id,source_stop_id,dest_stop_id,valid_from,valid_to,active) VALUES(?,?,?,?,?,?,?,?)", s)
    db.execute("INSERT INTO senior_passes VALUES('SEN001','Test Senior One',?,?,1)", (ok_from, ok_to))
    db.execute("INSERT INTO senior_passes VALUES('SEN002','Test Senior Expired',?,?,1)", (old_from, old_to))
    db.execute("INSERT INTO senior_passes VALUES('SEN003','Test Senior Inactive',?,?,0)", (ok_from, ok_to))
