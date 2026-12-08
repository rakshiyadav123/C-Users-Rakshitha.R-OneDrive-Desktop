"""Investigator assistant that answers ONLY from stored findings.

Default mode is deterministic (no hallucination possible). `build_llm_prompt` produces a grounded
prompt so any language model can be plugged in via `ask(..., llm=callable)`.
"""
SYSTEM_RULES = ("You assist an insurance claim investigator. Answer ONLY from the CASE DATA below. "
                "Separate VERIFIED FACTS from MODEL OUTPUTS/ASSUMPTIONS. If the data does not contain the "
                "answer, say so. Never invent evidence. Never state that fraud occurred.")


def _case_data(claim, findings):
    lines = [f"Claim {claim['claim_id']} | claimant {claim['claimant']} | claimed {claim['claimed_amount']} | "
             f"billed {claim['billed_amount']} | priority {claim['priority']} (score {claim['score']})"]
    for f in findings:
        tag = "VERIFIED" if f["verified_fact"] else "MODEL"
        lines.append(f"[{tag}/{f['severity']}] {f['title']}: {f['evidence']} -> {f['recommended_action']}")
    return "\n".join(lines)


def build_llm_prompt(claim, findings, question):
    return f"{SYSTEM_RULES}\n\nCASE DATA:\n{_case_data(claim, findings)}\n\nQUESTION: {question}"


def ask(claim, findings, question, llm=None):
    if llm:
        return llm(build_llm_prompt(claim, findings, question))
    q = question.lower()
    real = [f for f in findings if f["severity"] != "info"]
    if any(k in q for k in ("missing", "incomplete")):
        hits = [f for f in findings if f["code"] in ("MISSING_DOC", "MISSING_FIELD", "UNREADABLE_DOC")]
        return ("Missing / unreadable items:\n" + "\n".join(f"- {f['evidence']}" for f in hits)) if hits \
            else "No missing documents or fields were detected by the implemented checks."
    if any(k in q for k in ("inconsisten", "amount", "mismatch", "differ")):
        hits = [f for f in findings if f["code"] in ("AMOUNT_MISMATCH", "AMOUNT_UNDER", "NAME_MISMATCH",
                                                      "DATE_AFTER_CLAIM", "BILL_BEFORE_POLICY")]
        return ("Inconsistencies:\n" + "\n".join(f"- {f['title']}: {f['evidence']}" for f in hits)) if hits \
            else "No amount, name or date inconsistencies were detected."
    if "why" in q or "flag" in q:
        if not real:
            return f"Priority is {claim['priority']}: no significant issues were found."
        return (f"Priority is {claim['priority']} (score {claim['score']}) because of:\n"
                + "\n".join(f"- [{f['severity']}] {f['title']}" for f in real)
                + "\nA flag means the claim needs attention, not that fraud is established.")
    if any(k in q for k in ("next", "verify", "should")):
        return ("Suggested next steps:\n" + "\n".join(f"- {f['recommended_action']}" for f in real)) if real \
            else "No follow-up actions are suggested by the implemented checks."
    if any(k in q for k in ("summar", "evidence")):
        return _case_data(claim, findings)
    return ("I can answer: what is missing, which documents are inconsistent, why the claim was flagged, "
            "a summary of evidence, and what to verify next.")
