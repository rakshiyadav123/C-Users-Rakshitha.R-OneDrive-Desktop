"""Admin login, dashboard and management APIs."""
import base64, datetime
from functools import wraps
from flask import Blueprint, render_template, request, jsonify, session, redirect
from werkzeug.security import check_password_hash, generate_password_hash
import config, database as dbm, qr_verification as qrv, face_verification as fv

admin_bp = Blueprint("admin", __name__)


def need_admin(f):
    @wraps(f)
    def w(*a, **k):
        if not session.get("admin"):
            if request.path.startswith("/api/"):
                return jsonify({"ok": False, "code": "login_required", "message": config.msg("login_required")}), 401
            return redirect("/admin/login")
        return f(*a, **k)
    return w


def err(text, status=400):
    return jsonify({"ok": False, "message": {"en": text, "kn": text}}), status


@admin_bp.route("/admin/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        db = dbm.get_db()
        u = db.execute("SELECT * FROM admin_users WHERE username=?", (request.form.get("username", ""),)).fetchone()
        if u and check_password_hash(u["password_hash"], request.form.get("password", "")):
            session["admin"] = u["username"]
            return redirect("/admin")
        return render_template("login.html", error=True)
    return render_template("login.html", error=False)


@admin_bp.route("/admin/logout")
def logout():
    session.pop("admin", None)
    return redirect("/")


@admin_bp.route("/admin")
@need_admin
def dashboard():
    return render_template("admin.html")


@admin_bp.route("/api/admin/data")
@need_admin
def data():
    db = dbm.get_db()
    t = dbm.today()
    q = lambda sql, *a: db.execute(sql, a).fetchone()[0]
    stats = {
        "total": q("SELECT COUNT(*) FROM tickets"),
        "normal": q("SELECT COUNT(*) FROM tickets WHERE category='normal'"),
        "student": q("SELECT COUNT(*) FROM tickets WHERE category='student'"),
        "senior": q("SELECT COUNT(*) FROM tickets WHERE category='senior'"),
        "revenue": q("SELECT COALESCE(SUM(fare),0) FROM tickets"),
        "active_students": q("SELECT COUNT(*) FROM student_passes WHERE active=1 AND valid_to>=? AND valid_from<=?", t, t),
        "expired_students": q("SELECT COUNT(*) FROM student_passes WHERE valid_to<?", t),
        "failed": q("SELECT COUNT(*) FROM verification_logs WHERE result='fail'"),
    }
    routes = []
    for r in db.execute("SELECT * FROM routes"):
        routes.append({"id": r["id"], "name": r["name"], "stops": dbm.route_stops(db, r["id"])})
    rows = lambda sql: [dict(r) for r in db.execute(sql)]
    return jsonify({
        "stats": stats, "routes": routes, "settings": dbm.get_settings(db),
        "stops": rows("SELECT * FROM stops ORDER BY id"),
        "buses": rows("SELECT b.*, r.name route_name FROM buses b LEFT JOIN routes r ON r.id=b.route_id"),
        "students": rows("SELECT sp.*, (SELECT COUNT(*) FROM face_records f WHERE f.student_id=sp.student_id) faces FROM student_passes sp"),
        "seniors": rows("SELECT * FROM senior_passes"),
        "tickets": rows("SELECT t.ticket_no,t.category,t.passenger_ref,t.passengers,t.fare,t.payment_status,t.created_at,"
                        "b.bus_id,s1.name_en board,s2.name_en dest FROM tickets t JOIN buses b ON b.id=t.bus_row_id "
                        "JOIN stops s1 ON s1.id=t.board_stop_id JOIN stops s2 ON s2.id=t.dest_stop_id ORDER BY t.id DESC LIMIT 100"),
        "logs": rows("SELECT * FROM verification_logs ORDER BY id DESC LIMIT 100"),
    })


def _num(v, name):
    try:
        return float(v)
    except (TypeError, ValueError):
        raise ValueError("%s must be a number" % name)


@admin_bp.route("/api/admin/stop", methods=["POST"])
@need_admin
def add_stop():
    d = request.get_json(silent=True) or {}
    try:
        lat, lon = _num(d.get("latitude"), "Latitude"), _num(d.get("longitude"), "Longitude")
        if not (-90 <= lat <= 90 and -180 <= lon <= 180) or not d.get("name_en", "").strip():
            raise ValueError("Enter a name and valid latitude/longitude")
        db = dbm.get_db()
        db.execute("INSERT INTO stops(name_en,name_kn,aliases,latitude,longitude) VALUES(?,?,?,?,?)",
                   (d["name_en"].strip(), d.get("name_kn", "").strip(), d.get("aliases", "").strip(), lat, lon))
        db.commit()
    except Exception as e:
        return err(str(e) if isinstance(e, ValueError) else "Stop name already exists")
    return jsonify({"ok": True})


@admin_bp.route("/api/admin/stop/<int:sid>", methods=["DELETE"])
@need_admin
def del_stop(sid):
    db = dbm.get_db()
    if db.execute("SELECT 1 FROM route_stops WHERE stop_id=?", (sid,)).fetchone():
        return err("This stop is used in a route. Remove it from the route first.")
    db.execute("DELETE FROM stops WHERE id=?", (sid,))
    db.commit()
    return jsonify({"ok": True})


def _save_route(db, rid, name, stops):
    """stops = [{stop_id, dist_km}] in travelling order."""
    if not name.strip() or len(stops) < 2:
        raise ValueError("Route needs a name and at least 2 stops")
    ids = [int(s["stop_id"]) for s in stops]
    if len(set(ids)) != len(ids):
        raise ValueError("A stop is repeated in the route")
    dists = [_num(s["dist_km"], "Distance") for s in stops]
    if dists != sorted(dists) or dists[0] != 0:
        raise ValueError("Distances must start at 0 and never decrease")
    if rid is None:
        rid = db.execute("INSERT INTO routes(name) VALUES(?)", (name.strip(),)).lastrowid
    else:
        db.execute("UPDATE routes SET name=? WHERE id=?", (name.strip(), rid))
        db.execute("DELETE FROM route_stops WHERE route_id=?", (rid,))
    for i, (sid, dk) in enumerate(zip(ids, dists)):
        db.execute("INSERT INTO route_stops(route_id,stop_id,seq,dist_km) VALUES(?,?,?,?)", (rid, sid, i + 1, dk))
    db.commit()


@admin_bp.route("/api/admin/route", methods=["POST"])
@admin_bp.route("/api/admin/route/<int:rid>", methods=["PUT", "DELETE"])
@need_admin
def route(rid=None):
    db = dbm.get_db()
    try:
        if request.method == "DELETE":
            if db.execute("SELECT 1 FROM buses WHERE route_id=?", (rid,)).fetchone():
                return err("Buses use this route. Reassign them first.")
            if db.execute("SELECT 1 FROM student_passes WHERE route_id=?", (rid,)).fetchone():
                return err("Student passes use this route.")
            db.execute("DELETE FROM routes WHERE id=?", (rid,))
            db.commit()
        else:
            d = request.get_json(silent=True) or {}
            _save_route(db, rid, d.get("name", ""), d.get("stops", []))
    except Exception as e:
        return err(str(e) if isinstance(e, ValueError) else "Could not save route (name may already exist)")
    return jsonify({"ok": True})


@admin_bp.route("/api/admin/bus", methods=["POST"])
@admin_bp.route("/api/admin/bus/<int:bid>", methods=["PUT", "DELETE"])
@need_admin
def bus(bid=None):
    db = dbm.get_db()
    d = request.get_json(silent=True) or {}
    try:
        if request.method == "DELETE":
            if db.execute("SELECT 1 FROM tickets WHERE bus_row_id=?", (bid,)).fetchone():
                db.execute("UPDATE buses SET active=0 WHERE id=?", (bid,))
                db.commit()
                return jsonify({"ok": True, "note": "Bus has tickets, so it was marked inactive instead of deleted."})
            db.execute("DELETE FROM buses WHERE id=?", (bid,))
        else:
            if not d.get("bus_id", "").strip() or not d.get("bus_number", "").strip() or not d.get("route_id"):
                return err("Bus ID, bus number and route are required")
            vals = (d["bus_id"].strip(), d["bus_number"].strip(), int(d["route_id"]), 1 if d.get("active", True) else 0)
            if request.method == "POST":
                db.execute("INSERT INTO buses(bus_id,bus_number,route_id,active) VALUES(?,?,?,?)", vals)
            else:
                db.execute("UPDATE buses SET bus_id=?,bus_number=?,route_id=?,active=? WHERE id=?", vals + (bid,))
        db.commit()
    except Exception:
        return err("Could not save bus (Bus ID may already exist)")
    return jsonify({"ok": True})


@admin_bp.route("/api/admin/settings", methods=["POST"])
@need_admin
def settings():
    d = request.get_json(silent=True) or {}
    db = dbm.get_db()
    try:
        for k in config.DEFAULT_SETTINGS:
            if k in d:
                v = _num(d[k], k)
                if v < 0 or ("pct" in k and v > 100):
                    raise ValueError("%s is out of range" % k)
                db.execute("INSERT OR REPLACE INTO settings(key,value) VALUES(?,?)", (k, str(v)))
        db.commit()
    except ValueError as e:
        return err(str(e))
    return jsonify({"ok": True})


def _dates_ok(d):
    datetime.date.fromisoformat(d["valid_from"])
    datetime.date.fromisoformat(d["valid_to"])
    if d["valid_to"] < d["valid_from"]:
        raise ValueError("Expiry date is before start date")


@admin_bp.route("/api/admin/student", methods=["POST"])
@admin_bp.route("/api/admin/student/<sid>", methods=["PUT", "DELETE"])
@need_admin
def student(sid=None):
    db = dbm.get_db()
    d = request.get_json(silent=True) or {}
    try:
        if request.method == "DELETE":
            fv.clear_samples(db, sid)
            db.execute("DELETE FROM student_passes WHERE student_id=?", (sid,))
        else:
            _dates_ok(d)
            vals = [d["name"].strip(), int(d["route_id"]), int(d["source_stop_id"]), int(d["dest_stop_id"]),
                    d["valid_from"], d["valid_to"], 1 if d.get("active", True) else 0]
            if request.method == "POST":
                sid = d["student_id"].strip().upper()
                if not sid or not vals[0]:
                    return err("Student ID and name are required")
                db.execute("INSERT INTO student_passes(student_id,name,route_id,source_stop_id,dest_stop_id,"
                           "valid_from,valid_to,active) VALUES(?,?,?,?,?,?,?,?)", [sid] + vals)
                with open("%s/%s.png" % (config.QR_DIR, sid), "wb") as f:
                    f.write(qrv.make_qr_png(qrv.STUDENT_PREFIX + sid))
            else:
                db.execute("UPDATE student_passes SET name=?,route_id=?,source_stop_id=?,dest_stop_id=?,"
                           "valid_from=?,valid_to=?,active=? WHERE student_id=?", vals + [sid])
        db.commit()
    except ValueError as e:
        return err(str(e) or "Check the dates (YYYY-MM-DD)")
    except Exception:
        return err("Could not save student (ID may already exist, or a field is missing)")
    return jsonify({"ok": True})


@admin_bp.route("/api/admin/senior", methods=["POST"])
@admin_bp.route("/api/admin/senior/<pid>", methods=["PUT", "DELETE"])
@need_admin
def senior(pid=None):
    db = dbm.get_db()
    d = request.get_json(silent=True) or {}
    try:
        if request.method == "DELETE":
            db.execute("DELETE FROM senior_passes WHERE pass_id=?", (pid,))
        else:
            _dates_ok(d)
            act = 1 if d.get("active", True) else 0
            if request.method == "POST":
                db.execute("INSERT INTO senior_passes VALUES(?,?,?,?,?)",
                           (d["pass_id"].strip().upper(), d["name"].strip(), d["valid_from"], d["valid_to"], act))
            else:
                db.execute("UPDATE senior_passes SET name=?,valid_from=?,valid_to=?,active=? WHERE pass_id=?",
                           (d["name"].strip(), d["valid_from"], d["valid_to"], act, pid))
        db.commit()
    except ValueError as e:
        return err(str(e) or "Check the dates (YYYY-MM-DD)")
    except Exception:
        return err("Could not save senior pass")
    return jsonify({"ok": True})


@admin_bp.route("/api/admin/face/<sid>", methods=["POST", "DELETE"])
@need_admin
def face(sid):
    db = dbm.get_db()
    if not db.execute("SELECT 1 FROM student_passes WHERE student_id=?", (sid,)).fetchone():
        return err("Student not found", 404)
    if request.method == "DELETE":
        fv.clear_samples(db, sid)
        return jsonify({"ok": True, "count": 0})
    raw = (request.get_json(silent=True) or {}).get("image", "")
    try:
        data = base64.b64decode(raw.split(",", 1)[-1])
    except Exception:
        return err("Bad image")
    ok, code, count = fv.register_sample(db, sid, data)
    if not ok:
        return jsonify({"ok": False, "message": config.msg(code), "count": count}), 400
    return jsonify({"ok": True, "count": count, "needed": config.FACE_MIN_SAMPLES})


@admin_bp.route("/api/admin/password", methods=["POST"])
@need_admin
def password():
    pw = (request.get_json(silent=True) or {}).get("password", "")
    if len(pw) < 6:
        return err("Password must be at least 6 characters")
    db = dbm.get_db()
    db.execute("UPDATE admin_users SET password_hash=? WHERE username=?", (generate_password_hash(pw), session["admin"]))
    db.commit()
    return jsonify({"ok": True})
