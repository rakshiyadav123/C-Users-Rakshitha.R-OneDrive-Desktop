"""Command-line interface.  Run `python -m claimguard.cli --help`."""
import argparse
import json
import os

from .assistant import ask
from .pipeline import Pipeline
from .report import export_pdf
from .sample_data import generate
from .storage import Store


def _table(rows):
    print(f"{'ID':<9}{'Claimant':<16}{'Claimed':>10}  {'Priority':<8}{'Score':>5}  Status")
    for r in rows:
        print(f"{r['claim_id']:<9}{r['claimant']:<16}{r['claimed_amount']:>10,.0f}  "
              f"{r['priority']:<8}{r['score']:>5}  {r['status']}")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="claimguard")
    ap.add_argument("--db", default="claimguard.db")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("demo", help="generate sample claims, process them, export PDFs")
    p = sub.add_parser("process", help="process a claims JSON file (one claim or a list)")
    p.add_argument("file")
    p = sub.add_parser("history", help="list/search claims")
    p.add_argument("--status"); p.add_argument("--priority"); p.add_argument("--claimant")
    p.add_argument("--id", dest="claim_id")
    p = sub.add_parser("show", help="print a report"); p.add_argument("claim_id")
    p = sub.add_parser("pdf", help="export a report as PDF"); p.add_argument("claim_id"); p.add_argument("out")
    p = sub.add_parser("ask", help="ask the assistant"); p.add_argument("claim_id"); p.add_argument("question")
    p = sub.add_parser("review", help="record a human review decision")
    p.add_argument("claim_id"); p.add_argument("status", choices=["in_review", "cleared", "needs_info", "escalated"])
    p.add_argument("--by", default="investigator"); p.add_argument("--comment")
    p = sub.add_parser("feedback", help="was a finding useful?")
    p.add_argument("claim_id"); p.add_argument("code"); p.add_argument("useful", choices=["yes", "no"])
    sub.add_parser("stats", help="dashboard numbers")
    p = sub.add_parser("audit", help="audit log"); p.add_argument("--id", dest="claim_id")
    a = ap.parse_args(argv)

    store = Store(a.db)
    if a.cmd == "demo":
        claims = generate("samples")
        pipe = Pipeline(store)
        pipe.process_batch(claims, "samples")
        _table(store.search())
        os.makedirs("reports", exist_ok=True)
        for r in store.search():
            export_pdf(store.get_report(r["claim_id"]), f"reports/{r['claim_id']}.pdf")
        print("\nPDF reports written to ./reports ; try: python -m claimguard.cli show CLM-002")
        print("Model self-test (synthetic):", pipe.detector.evaluate())
    elif a.cmd == "process":
        with open(a.file) as f:
            data = json.load(f)
        pipe = Pipeline(store)
        pipe.process_batch(data if isinstance(data, list) else [data], os.path.dirname(os.path.abspath(a.file)))
        _table(store.search())
    elif a.cmd == "history":
        _table(store.search(a.claim_id, a.status, a.priority, claimant=a.claimant))
    elif a.cmd == "show":
        print(store.get_report(a.claim_id) or "Claim not found")
    elif a.cmd == "pdf":
        print("Wrote", export_pdf(store.get_report(a.claim_id), a.out)); store.log("pdf_export", a.claim_id)
    elif a.cmd == "ask":
        c = store.get_claim(a.claim_id)
        print(ask(c, store.get_findings(a.claim_id), a.question) if c else "Claim not found")
        store.log("assistant_query", a.claim_id, a.question[:80])
    elif a.cmd == "review":
        store.set_status(a.claim_id, a.status, a.by)
        if a.comment:
            store.add_comment(a.claim_id, a.by, a.comment)
        print("Recorded.")
    elif a.cmd == "feedback":
        store.add_feedback(a.claim_id, a.code, a.useful == "yes"); print("Thanks.")
    elif a.cmd == "stats":
        print(json.dumps(store.stats(), indent=2)); print(store.feedback_stats())
    elif a.cmd == "audit":
        for r in store.audit_log(a.claim_id):
            print(r["ts"], r["actor"], r["action"], r["claim_id"], r["detail"])


if __name__ == "__main__":
    main()
