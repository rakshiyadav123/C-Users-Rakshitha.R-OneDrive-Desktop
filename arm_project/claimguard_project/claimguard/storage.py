"""SQLite storage: claims, findings, reports, audit log, comments, feedback."""
import json
import sqlite3
from datetime import datetime

SCHEMA = """
CREATE TABLE IF NOT EXISTS claims(
  claim_id TEXT PRIMARY KEY, claimant TEXT, policy_number TEXT, claim_date TEXT,
  claimed_amount REAL, billed_amount REAL, bill_number TEXT, bill_date TEXT,
  priority TEXT, score INTEGER, status TEXT, created_at TEXT);
CREATE TABLE IF NOT EXISTS findings(claim_id TEXT, data TEXT);
CREATE TABLE IF NOT EXISTS reports(claim_id TEXT PRIMARY KEY, markdown TEXT);
CREATE TABLE IF NOT EXISTS audit_log(ts TEXT, actor TEXT, action TEXT, claim_id TEXT, detail TEXT);
CREATE TABLE IF NOT EXISTS comments(ts TEXT, claim_id TEXT, author TEXT, text TEXT);
CREATE TABLE IF NOT EXISTS feedback(ts TEXT, claim_id TEXT, finding_code TEXT, useful INTEGER);
"""


def _now():
    return datetime.now().isoformat(timespec="seconds")


class Store:
    def __init__(self, path="claimguard.db"):
        self.db = sqlite3.connect(path)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)

    # audit
    def log(self, action, claim_id="", detail="", actor="system"):
        self.db.execute("INSERT INTO audit_log VALUES(?,?,?,?,?)", (_now(), actor, action, claim_id, detail))
        self.db.commit()

    def audit_log(self, claim_id=None):
        q, a = "SELECT * FROM audit_log", ()
        if claim_id:
            q, a = q + " WHERE claim_id=?", (claim_id,)
        return [dict(r) for r in self.db.execute(q + " ORDER BY ts", a)]

    # claims
    def save_case(self, c, findings, report_md):
        self.db.execute("DELETE FROM findings WHERE claim_id=?", (c["claim_id"],))
        self.db.execute("INSERT OR REPLACE INTO claims VALUES(?,?,?,?,?,?,?,?,?,?,?,?)", (
            c["claim_id"], c["claimant_name"], c.get("policy_number"), str(c.get("claim_date")),
            c.get("claimed_amount"), c.get("_billed_amount"), c.get("_bill_number"),
            str(c.get("_bill_date") or ""), c["priority"], c["score"], "pending_review", _now()))
        for f in findings:
            self.db.execute("INSERT INTO findings VALUES(?,?)", (c["claim_id"], json.dumps(f.to_dict())))
        self.db.execute("INSERT OR REPLACE INTO reports VALUES(?,?)", (c["claim_id"], report_md))
        self.db.commit()

    def get_claim(self, claim_id):
        r = self.db.execute("SELECT * FROM claims WHERE claim_id=?", (claim_id,)).fetchone()
        return dict(r) if r else None

    def get_findings(self, claim_id):
        return [json.loads(r["data"]) for r in
                self.db.execute("SELECT data FROM findings WHERE claim_id=?", (claim_id,))]

    def get_report(self, claim_id):
        r = self.db.execute("SELECT markdown FROM reports WHERE claim_id=?", (claim_id,)).fetchone()
        return r["markdown"] if r else None

    def search(self, claim_id=None, status=None, priority=None, date_from=None, date_to=None, claimant=None):
        q, a = "SELECT * FROM claims WHERE 1=1", []
        for col, val, op in (("claim_id", claim_id, "="), ("status", status, "="), ("priority", priority, "="),
                             ("claim_date", date_from, ">="), ("claim_date", date_to, "<="),
                             ("claimant", f"%{claimant}%" if claimant else None, "LIKE")):
            if val:
                q += f" AND {col} {op} ?"
                a.append(val)
        order = "CASE priority WHEN 'High' THEN 0 WHEN 'Medium' THEN 1 ELSE 2 END, score DESC"
        return [dict(r) for r in self.db.execute(q + " ORDER BY " + order, a)]

    def prior_claims(self, claimant, exclude_id):
        return [dict(r) for r in self.db.execute(
            "SELECT * FROM claims WHERE lower(claimant)=lower(?) AND claim_id<>?", (claimant, exclude_id))]

    def bill_number_matches(self, bill_number, exclude_id):
        return [dict(r) for r in self.db.execute(
            "SELECT * FROM claims WHERE bill_number=? AND claim_id<>?", (bill_number, exclude_id))]

    # review workflow
    def set_status(self, claim_id, status, actor):
        self.db.execute("UPDATE claims SET status=? WHERE claim_id=?", (status, claim_id))
        self.db.commit()
        self.log("status_change", claim_id, status, actor)

    def add_comment(self, claim_id, author, text):
        self.db.execute("INSERT INTO comments VALUES(?,?,?,?)", (_now(), claim_id, author, text))
        self.db.commit()
        self.log("comment_added", claim_id, text[:80], author)

    def comments(self, claim_id):
        return [dict(r) for r in self.db.execute("SELECT * FROM comments WHERE claim_id=? ORDER BY ts", (claim_id,))]

    def add_feedback(self, claim_id, code, useful, actor="investigator"):
        self.db.execute("INSERT INTO feedback VALUES(?,?,?,?)", (_now(), claim_id, code, int(useful)))
        self.db.commit()
        self.log("feedback", claim_id, f"{code}:{'useful' if useful else 'not useful'}", actor)

    def feedback_stats(self):
        return [dict(r) for r in self.db.execute(
            "SELECT finding_code, COUNT(*) n, SUM(useful) useful FROM feedback GROUP BY finding_code")]

    def stats(self):
        return {
            "by_priority": {r[0]: r[1] for r in self.db.execute("SELECT priority, COUNT(*) FROM claims GROUP BY priority")},
            "by_status": {r[0]: r[1] for r in self.db.execute("SELECT status, COUNT(*) FROM claims GROUP BY status")},
            "by_finding": {r[0]: r[1] for r in self.db.execute(
                "SELECT json_extract(data,'$.code'), COUNT(*) FROM findings GROUP BY 1 ORDER BY 2 DESC")},
        }
