from flask import Flask, render_template, request, jsonify, send_file
from werkzeug.utils import secure_filename
import qrcode, io, uuid, os, json
from datetime import datetime, timezone

app = Flask(__name__)
app.config["SECRET_KEY"] = os.getenv("FLASK_SECRET_KEY", "change-this-before-deployment")
TICKETS_FILE = "tickets.json"

def load_tickets():
    if not os.path.exists(TICKETS_FILE):
        return []
    try:
        with open(TICKETS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError):
        return []

def save_ticket(ticket):
    tickets = load_tickets()
    tickets.append(ticket)
    with open(TICKETS_FILE, "w", encoding="utf-8") as f:
        json.dump(tickets, f, indent=2)

@app.get("/")
def home():
    return render_template("index.html")

@app.post("/api/create-payment")
def create_payment():
    """
    Demo scaffold only:
    Generates a UPI payment-intent QR. A UPI URI/QR alone does NOT prove payment.
    Do not issue a real ticket from the client-side demo confirmation.
    For production, replace this endpoint with a payment gateway QR/order API
    and confirm payment server-side using the provider's signed webhook/API.
    """
    data = request.get_json(force=True)
    try:
        amount = round(float(data.get("amount", 0)), 2)
    except (TypeError, ValueError):
        return jsonify(error="Invalid fare amount"), 400
    if amount <= 0:
        return jsonify(error="Fare must be greater than zero"), 400

    booking_id = uuid.uuid4().hex[:12].upper()
    payee_vpa = os.getenv("UPI_VPA", "YOUR-UPI-ID@BANK")
    payee_name = os.getenv("UPI_PAYEE_NAME", "KSRTC Ticketing Demo")
    # This creates a payment request only; payment status is not verified.
    upi_uri = f"upi://pay?pa={payee_vpa}&pn={payee_name.replace(' ', '%20')}&am={amount:.2f}&cu=INR&tn=KSRTC-{booking_id}"

    img = qrcode.make(upi_uri)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return jsonify(
        booking_id=booking_id,
        amount=amount,
        upi_uri=upi_uri,
        qr_data_url="data:image/png;base64," + __import__("base64").b64encode(buf.getvalue()).decode("ascii"),
        mode="DEMO_ONLY",
        message="QR generated. Payment must be verified by a payment provider before issuing a real ticket."
    )

@app.post("/api/demo-confirm-payment")
def demo_confirm_payment():
    """
    Local demonstration only. This endpoint is intentionally labelled demo.
    It must be disabled in production. It does not verify a bank/UPI transaction.
    """
    data = request.get_json(force=True)
    booking_id = str(data.get("booking_id", "")).strip()
    passenger = str(data.get("passenger", "Passenger")).strip()[:80]
    origin = str(data.get("origin", "")).strip()[:80]
    destination = str(data.get("destination", "")).strip()[:80]
    amount = data.get("amount")
    if not booking_id or not origin or not destination:
        return jsonify(error="Booking, origin and destination are required"), 400
    try:
        amount = round(float(amount), 2)
    except (TypeError, ValueError):
        return jsonify(error="Invalid amount"), 400

    ticket = {
        "ticket_id": "KSRTC-" + uuid.uuid4().hex[:10].upper(),
        "booking_id": booking_id,
        "passenger": passenger,
        "origin": origin,
        "destination": destination,
        "amount_inr": amount,
        "payment_status": "DEMO_NOT_VERIFIED",
        "issued_at": datetime.now(timezone.utc).isoformat(),
        "note": "Demonstration ticket only; no real payment was verified."
    }
    save_ticket(ticket)
    return jsonify(ticket=ticket, ticket_qr_url=f"/ticket-qr/{ticket['ticket_id']}")

@app.get("/ticket-qr/<ticket_id>")
def ticket_qr(ticket_id):
    ticket = next((t for t in load_tickets() if t["ticket_id"] == ticket_id), None)
    if not ticket:
        return "Ticket not found", 404
    payload = json.dumps(ticket, separators=(",", ":"))
    img = qrcode.make(payload)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return send_file(buf, mimetype="image/png", download_name=f"{secure_filename(ticket_id)}.png")

@app.get("/health")
def health():
    return jsonify(status="ok")

if __name__ == "__main__":
    # Local development only. Use a production WSGI server for deployment.
    app.run(host="127.0.0.1", port=5000, debug=True)
