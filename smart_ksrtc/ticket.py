"""Ticket creation and saving."""
import os
import config, database as dbm, qr_verification as qrv


def new_ticket_no(db):
    d = dbm.today().replace("-", "")
    n = db.execute("SELECT COUNT(*) c FROM tickets WHERE ticket_no LIKE ?", ("KT" + d + "%",)).fetchone()["c"] + 1
    return "KT%s%04d" % (d, n)


def create_ticket(db, bus, category, ref, passengers, board_id, dest_id, fare_info, method, pass_status):
    no = new_ticket_no(db)
    total = fare_info["total"]
    pay_status = "PAID (%s)" % method.upper() if total > 0 else "NO PAYMENT NEEDED"
    cur = db.execute(
        "INSERT INTO tickets(ticket_no,bus_row_id,category,passenger_ref,passengers,board_stop_id,dest_stop_id,"
        "distance_km,fare,payment_status,pass_status,created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
        (no, bus["id"], category, ref, passengers, board_id, dest_id, fare_info["distance_km"], total,
         pay_status, pass_status, dbm.now()))
    tid = cur.lastrowid
    db.execute("INSERT INTO payments(ticket_id,method,amount,status,created_at) VALUES(?,?,?,?,?)",
               (tid, method, total, "SUCCESS", dbm.now()))
    db.commit()
    with open(os.path.join(config.TICKET_DIR, no + ".png"), "wb") as f:
        f.write(qrv.make_qr_png(qrv.TICKET_PREFIX + no))
    return no


def get_ticket(db, no):
    return db.execute(
        "SELECT t.*, b.bus_id, b.bus_number, s1.name_en board_en, s1.name_kn board_kn, "
        "s2.name_en dest_en, s2.name_kn dest_kn FROM tickets t "
        "JOIN buses b ON b.id=t.bus_row_id JOIN stops s1 ON s1.id=t.board_stop_id "
        "JOIN stops s2 ON s2.id=t.dest_stop_id WHERE t.ticket_no=?", (no,)).fetchone()


def ticket_text(t):
    lines = [config.PROJECT_NAME, "-" * 32,
             "Ticket No : " + t["ticket_no"], "Bus ID    : " + t["bus_id"], "Bus No    : " + t["bus_number"],
             "Category  : " + t["category"].title(), "Passenger : %s x%d" % (t["passenger_ref"] or "-", t["passengers"]),
             "From      : " + t["board_en"], "To        : " + t["dest_en"],
             "Date/Time : " + t["created_at"], "Distance  : %.1f km" % t["distance_km"],
             "Fare      : Rs %.0f" % t["fare"], "Payment   : " + t["payment_status"],
             "Pass check: " + t["pass_status"], "-" * 32, "Demo fare - not an official KSRTC ticket"]
    return "\n".join(lines)
