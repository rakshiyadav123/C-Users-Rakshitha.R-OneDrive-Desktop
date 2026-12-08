"""QR code creation/reading and pass checking."""
import numpy as np, cv2
import database as dbm

STUDENT_PREFIX = "KSRTC-STU:"
TICKET_PREFIX = "KSRTC-TKT:"


def make_qr_png(data):
    """Return PNG bytes for a QR code. Uses 'qrcode' library, or OpenCV if it is missing."""
    try:
        import qrcode, io
        img = qrcode.make(data)
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return buf.getvalue()
    except ImportError:
        q = cv2.QRCodeEncoder.create().encode(data)
        q = cv2.resize(q, None, fx=8, fy=8, interpolation=cv2.INTER_NEAREST)
        q = cv2.copyMakeBorder(q, 40, 40, 40, 40, cv2.BORDER_CONSTANT, value=255)
        return cv2.imencode(".png", q)[1].tobytes()


def decode_qr(image_bytes):
    arr = np.frombuffer(image_bytes, np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if img is None:
        return None
    det = cv2.QRCodeDetector()
    text, _, _ = det.detectAndDecode(img)
    if not text:   # try a bigger and a grey copy
        big = cv2.resize(img, None, fx=1.6, fy=1.6)
        text, _, _ = det.detectAndDecode(cv2.cvtColor(big, cv2.COLOR_BGR2GRAY))
    return text or None


def pass_date_check(row):
    """Common checks for student and senior passes. Returns error code or None."""
    if not row["active"]:
        return "pass_inactive"
    t = dbm.today()
    if row["valid_to"] < t:
        return "pass_expired"
    if row["valid_from"] > t:
        return "pass_not_started"
    return None


def check_student(db, student_id, bus_route_id):
    """Returns (error_code or None, row)."""
    row = db.execute("SELECT * FROM student_passes WHERE student_id=?", (student_id,)).fetchone()
    if not row:
        return "pass_not_found", None
    err = pass_date_check(row)
    if err:
        return err, row
    if row["route_id"] != bus_route_id:
        return "wrong_route", row
    return None, row


def stops_permitted(db, row, board_id, dest_id):
    seqs = {s["id"]: s["seq"] for s in dbm.route_stops(db, row["route_id"])}
    try:
        return (seqs[row["source_stop_id"]] <= seqs[board_id]
                and seqs[dest_id] <= seqs[row["dest_stop_id"]])
    except KeyError:
        return False


def check_senior(db, pass_id):
    row = db.execute("SELECT * FROM senior_passes WHERE pass_id=?", (pass_id,)).fetchone()
    if not row:
        return "pass_not_found", None
    return pass_date_check(row), row
