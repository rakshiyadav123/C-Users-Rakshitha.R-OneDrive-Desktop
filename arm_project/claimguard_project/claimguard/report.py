"""Structured investigation report (Markdown + PDF)."""
import os
from datetime import datetime

from .risk import CRITERIA

DISCLAIMER = ("This report is decision support for a human investigator. It does not establish fraud "
              "and must not be used to reject a claim automatically.")


def build_report(claim, docs, findings, priority, score):
    L = [f"# Investigation Report: Claim {claim['claim_id']}",
         f"_Generated {datetime.now():%Y-%m-%d %H:%M}_", "", f"> {DISCLAIMER}", "",
         "## Summary",
         f"- Claimant: {claim['claimant_name']}",
         f"- Policy: {claim.get('policy_number', 'n/a')}",
         f"- Claim date: {claim.get('claim_date')}",
         f"- Claimed amount: ₹{claim.get('claimed_amount', 0):,.0f}",
         f"- Documented (billed) amount: "
         + (f"₹{claim['_billed_amount']:,.0f}" if claim.get("_billed_amount") else "not available"),
         f"- **Review priority: {priority}** (score {score})", f"- Findings: {len(findings)}", "",
         "## Documents processed"]
    for d in docs:
        status = f"ERROR: {d.error}" if d.error else f"{len(d.fields)} fields, via {d.method}"
        L.append(f"- {os.path.basename(d.path)} ({d.doc_type}): {status}")
    L += ["", "## Findings"]
    if not findings:
        L.append("No issues were identified by the implemented checks.")
    for i, f in enumerate(sorted(findings, key=lambda f: -["info", "low", "medium", "high"].index(f.severity)), 1):
        kind = "Verified from documents" if f.verified_fact else "Model output / needs confirmation"
        L += [f"### {i}. {f.title} [{f.severity.upper()}]",
              f"- **Evidence:** {f.evidence}", f"- **Recommended action:** {f.recommended_action}",
              f"- **Basis:** {kind} (source: {f.source})", ""]
    L += ["## Method", f"- Prioritisation: {CRITERIA}",
          "- Checks: completeness, amount/name/date consistency, duplicate search, Isolation Forest anomaly detection.",
          "- Limitations: regex extraction can misread documents; the ML model is trained on reference "
          "data that may not match the real population; anomalies are not fraud."]
    return "\n".join(L)


def export_pdf(markdown, path):
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer
    from xml.sax.saxutils import escape
    ss = getSampleStyleSheet()
    story = []
    for line in markdown.replace("₹", "Rs. ").split("\n"):
        if not line.strip():
            story.append(Spacer(1, 6)); continue
        style, text = ss["BodyText"], line
        if line.startswith("### "): style, text = ss["Heading3"], line[4:]
        elif line.startswith("## "): style, text = ss["Heading2"], line[3:]
        elif line.startswith("# "): style, text = ss["Title"], line[2:]
        elif line.startswith("- "): text = "• " + line[2:]
        elif line.startswith("> "): text = line[2:]
        text = escape(text).replace("**", "")
        story.append(Paragraph(text, style))
    SimpleDocTemplate(path, pagesize=A4).build(story)
    return path
