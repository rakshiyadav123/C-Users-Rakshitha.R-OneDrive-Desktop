"""Smart KSRTC Ticketing System - main Flask app (passenger side).
Run:  python app.py   then open  http://127.0.0.1:5000"""
import base64, os
from flask import Flask, render_template, request, jsonify, session, Response, abort
import config, database as dbm, fare as farem, ticket as tk, location as loc
import voice as vc, qr_verification as qrv, face_verification as fv
from admin import admin_bp

app = Flask(__name__)
app.secret_key = config.SECRET_KEY
app.register_blueprint(admin_bp)
app.teardown_appcontext(dbm.close_db)
dbm.init_db()


def make_test_qr_codes():
    """Create QR images for every student/senior pass (static/qrcodes/)."""
    db = dbm.get_db()
    for r in db.execute("SELECT student_id FROM student_passes"):
        p = os.path.join(config.QR_DIR, r["student_id"] + ".png")
        if not os.path.exists(p):
            open(p, "wb").write(qrv.make_qr_png(qrv.STUDENT_PREFIX + r["student_id"]))
    for r in db.execute("SELECT pass_id FROM senior_passes"):
        p = os.path.join(config.QR_DIR, r["pass_id"] + ".png")
        if not os.path.exists(p):
            open(p, "wb").write(qrv.make_qr_png("KSRTC-SEN:" + r["pass_id"]))


make_test_qr_codes()


def jerr(code, status=400, **extra):
    d = {"ok": False, "code": code, "message": config.msg(code)}
    d.update(extra)
    return jsonify(d), status


def img_from_request(data):
    raw = (data or {}).get("image", "")
    if "," in raw:
        raw = raw.split(",", 1)[1]
    try:
        return base64.b64decode(raw)
    except Exception:
        return None


def get_bus(db, bus_row_id):
    return db.execute("SELECT * FROM buses WHERE id=? AND active=1", (bus_row_id,)).fetchone()


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/book")
def book():
    cat = request.args.get("cat", "normal")
    if cat not in ("normal", "student", "senior"):
        cat = "normal"
    return render_template("booking.html", cat=cat)


@app.route("/api/buses")
def api_buses():
    db = dbm.get_db()
    out = []
    for b in db.execute("SELECT b.*, r.name route_name FROM buses b JOIN routes r ON r.id=b.route_id WHERE b.active=1"):
        d = dict(b)
        d["stops"] = dbm.route_stops(db, b["route_id"])
        out.append(d)
    return jsonify(out)


@app.route("/api/location", methods=["POST"])
def api_location():
    data = request.get_json(silent=True) or {}
    db = dbm.get_db()
    bus = get_bus(db, data.get("bus_id"))
    if not bus:
        return jerr("no_bus")
    try:
        lat, lon = float(data["lat"]), float(data["lon"])
    except (KeyError, TypeError, ValueError):
        return jerr("bad_input")
    acc = data.get("accuracy")
    r = loc.nearest_stop(dbm.route_stops(db, bus["route_id"]), lat, lon, float(acc) if acc is not None else None)
    r["ok"] = True
    r["warn_message"] = config.msg(r["warn"]) if r["warn"] else None
    return jsonify(r)


@app.route("/api/voice", methods=["POST"])
def api_voice():
    data = request.get_json(silent=True) or {}
    db = dbm.get_db()
    bus = get_bus(db, data.get("bus_id"))
    if not bus:
        return jerr("no_bus")
    texts = data.get("texts") or data.get("text") or []
    all_stops = [dict(r) for r in db.execute("SELECT * FROM stops")]
    r = vc.parse_command(texts, dbm.route_stops(db, bus["route_id"]), all_stops)
    if r["status"] == "ok":
        r["ok"] = True
        return jsonify(r)
    code = "dest_not_on_route" if r["status"] == "not_on_route" else "dest_not_found"
    return jerr(code, heard=r.get("heard"), stop=r.get("stop"))


@app.route("/api/student/scan", methods=["POST"])
def api_student_scan():
    data = request.get_json(silent=True) or {}
    db = dbm.get_db()
    bus = get_bus(db, data.get("bus_id"))
    if not bus:
        return jerr("no_bus")
    session.pop("student_id", None)
    session.pop("face_ok", None)
    session["face_tries"] = 0
    code = data.get("code")
    if not code:
        raw = img_from_request(data)
        code = qrv.decode_qr(raw) if raw else None
    if not code or not code.startswith(qrv.STUDENT_PREFIX):
        dbm.log_verification(db, "student_qr", None, "fail", "invalid_qr")
        return jerr("invalid_qr")
    sid = code[len(qrv.STUDENT_PREFIX):].strip()
    err, row = qrv.check_student(db, sid, bus["route_id"])
    if err:
        dbm.log_verification(db, "student_qr", sid, "fail", err)
        return jerr(err)
    dbm.log_verification(db, "student_qr", sid, "pass", "")
    session["student_id"] = sid
    return jsonify({"ok": True, "student_id": sid, "name": row["name"],
                    "valid_to": row["valid_to"], "face_registered": bool(row["face_registered"])})


@app.route("/api/face/verify", methods=["POST"])
def api_face_verify():
    sid = session.get("student_id")
    if not sid:
        return jerr("not_verified")
    db = dbm.get_db()
    if session.get("face_tries", 0) >= config.FACE_MAX_TRIES:
        return jerr("face_retries")
    ok, code, score = fv.verify(sid, img_from_request(request.get_json(silent=True)) or b"")
    if ok:
        session["face_ok"] = True
        dbm.log_verification(db, "face", sid, "pass", "score=%s" % score)
        return jsonify({"ok": True, "score": score})
    session["face_tries"] = session.get("face_tries", 0) + 1
    dbm.log_verification(db, "face", sid, "fail", "%s score=%s" % (code, score))
    left = config.FACE_MAX_TRIES - session["face_tries"]
    return jerr(code, score=score, tries_left=left)


@app.route("/api/senior/verify", methods=["POST"])
def api_senior_verify():
    data = request.get_json(silent=True) or {}
    pid = str(data.get("pass_id", "")).strip().upper()
    if pid.startswith("KSRTC-SEN:"):
        pid = pid.split(":", 1)[1]
    db = dbm.get_db()
    session.pop("senior_id", None)
    err, row = qrv.check_senior(db, pid)
    if err:
        dbm.log_verification(db, "senior_pass", pid, "fail", err)
        return jerr(err)
    dbm.log_verification(db, "senior_pass", pid, "pass", "")
    session["senior_id"] = pid
    return jsonify({"ok": True, "pass_id": pid, "name": row["name"], "valid_to": row["valid_to"]})


def _fare_from(db, data, bus):
    try:
        return farem.calculate(db, bus["route_id"], int(data["board_stop_id"]), int(data["dest_stop_id"]),
                               data.get("category", "normal"), data.get("count", 1)), None
    except farem.FareError as e:
        return None, e.code
    except (KeyError, TypeError, ValueError):
        return None, "bad_input"


@app.route("/api/fare", methods=["POST"])
def api_fare():
    data = request.get_json(silent=True) or {}
    db = dbm.get_db()
    bus = get_bus(db, data.get("bus_id"))
    if not bus:
        return jerr("no_bus")
    f, err = _fare_from(db, data, bus)
    if err:
        return jerr(err)
    return jsonify({"ok": True, **f})


@app.route("/api/book", methods=["POST"])
def api_book():
    data = request.get_json(silent=True) or {}
    db = dbm.get_db()
    bus = get_bus(db, data.get("bus_id"))
    if not bus:
        return jerr("no_bus")
    cat = data.get("category", "normal")
    if cat not in ("normal", "student", "senior"):
        return jerr("bad_input")
    f, err = _fare_from(db, data, bus)
    if err:
        return jerr(err)
    ref, pass_status = None, "Not required"
    board, dest = int(data["board_stop_id"]), int(data["dest_stop_id"])
    if cat == "student":
        sid = session.get("student_id")
        if not sid or not session.get("face_ok"):
            return jerr("not_verified")
        err, row = qrv.check_student(db, sid, bus["route_id"])     # re-check at booking time
        if err:
            return jerr(err)
        if not qrv.stops_permitted(db, row, board, dest):
            dbm.log_verification(db, "student_stops", sid, "fail", "stop_not_permitted")
            return jerr("stop_not_permitted")
        ref, pass_status = sid, "QR + Face VERIFIED"
    elif cat == "senior":
        pid = session.get("senior_id")
        if not pid:
            return jerr("not_verified")
        err, row = qrv.check_senior(db, pid)
        if err:
            return jerr(err)
        ref, pass_status = pid, "Senior pass VERIFIED"
    method = data.get("payment_method", "cash")
    if f["total"] > 0:
        if method not in ("cash", "upi"):
            return jerr("bad_payment")
        if method == "upi" and data.get("simulate_fail"):
            db.execute("INSERT INTO payments(ticket_id,method,amount,status,created_at) VALUES(NULL,?,?,?,?)",
                       (method, f["total"], "FAILED", dbm.now()))
            db.commit()
            return jerr("payment_failed")
    else:
        method = "none"
    no = tk.create_ticket(db, bus, cat, ref, f["count"], board, dest, f, method, pass_status)
    for k in ("student_id", "face_ok", "senior_id", "face_tries"):
        session.pop(k, None)
    return jsonify({"ok": True, "ticket_no": no, "url": "/ticket/" + no})


@app.route("/ticket/<no>")
def ticket_page(no):
    t = tk.get_ticket(dbm.get_db(), no)
    if not t:
        abort(404)
    return render_template("ticket.html", t=t, project=config.PROJECT_NAME)


@app.route("/ticket/<no>/qr.png")
def ticket_qr(no):
    return Response(qrv.make_qr_png(qrv.TICKET_PREFIX + no), mimetype="image/png")


@app.route("/ticket/<no>/download")
def ticket_download(no):
    t = tk.get_ticket(dbm.get_db(), no)
    if not t:
        abort(404)
    return Response(tk.ticket_text(t), mimetype="text/plain",
                    headers={"Content-Disposition": "attachment; filename=%s.txt" % no})


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
