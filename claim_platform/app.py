"""Investigator dashboard. Run:  streamlit run app.py"""
import os
from datetime import datetime
import pandas as pd
import streamlit as st
from engine import score_all

LOG = "data/decisions.csv"
st.set_page_config(page_title="AI Claim Investigation Platform", layout="wide")
st.title("AI Claim Investigation Platform")
st.caption("Decision-support prototype on fictional data. The investigator makes every final decision.")


@st.cache_data
def get_scores():
    return score_all()


df = get_scores()

# ---------- sidebar filters ----------
st.sidebar.header("Filters")
levels = st.sidebar.multiselect("Priority", ["HIGH", "MEDIUM", "LOW"], default=["HIGH", "MEDIUM"])
ctypes = st.sidebar.multiselect("Claim type", sorted(df.claim_type.unique()),
                                default=sorted(df.claim_type.unique()))
view = df[df.priority.isin(levels) & df.claim_type.isin(ctypes)]

c1, c2, c3, c4 = st.columns(4)
c1.metric("Claims", len(df))
c2.metric("HIGH", int((df.priority == "HIGH").sum()))
c3.metric("MEDIUM", int((df.priority == "MEDIUM").sum()))
c4.metric("Missing documents", int(df.needs_info.sum()))

# ---------- ranked list ----------
st.subheader("Ranked claims")
st.dataframe(
    view[["claim_id", "claim_type", "amount", "risk_score", "priority",
          "anomaly_score", "needs_info"]],
    use_container_width=True, hide_index=True, height=300)

# ---------- claim detail ----------
st.subheader("Claim detail")
if view.empty:
    st.info("No claims match the filters.")
    st.stop()

claim_id = st.selectbox("Select a claim", view.claim_id.tolist())
row = df[df.claim_id == claim_id].iloc[0]

left, right = st.columns([1, 1])
with left:
    st.markdown("**Extracted and verified fields**")
    st.table(pd.Series({
        "Claim ID": row.claim_id, "Policy": row.policy_id,
        "Claimant": row.claimant_name, "Policy holder": row.holder_name,
        "Amount": f"{row.amount:,.0f}", "Peer average": f"{row.peer_avg:,.0f}",
        "Amount vs peers": f"{row.amount_ratio:.1f}x",
        "Days since policy start": int(row.days_since_start),
        "Invoice": row.invoice_no,
    }, name="Value"))
with right:
    colour = {"HIGH": "red", "MEDIUM": "orange", "LOW": "green"}[row.priority]
    st.markdown(f"### Risk score: {row.risk_score} · :{colour}[{row.priority}]")
    st.markdown("**Why this score (rules that fired)**")
    if row.reasons:
        for r in row.reasons:
            st.write("• " + r)
    else:
        st.write("No rules fired.")
    st.caption(f"Anomaly model score: {row.anomaly_score} (0 = typical, 1 = very unusual)")

# ---------- decision + audit log ----------
st.markdown("**Investigator decision**")
note = st.text_input("Note (optional)")
b1, b2, b3 = st.columns(3)
decision = None
if b1.button("Approve"):
    decision = "APPROVE"
if b2.button("Reject"):
    decision = "REJECT"
if b3.button("Request more info"):
    decision = "REQUEST_INFO"

if decision:
    entry = pd.DataFrame([{
        "time": datetime.now().isoformat(timespec="seconds"),
        "claim_id": row.claim_id, "risk_score": row.risk_score,
        "priority": row.priority, "reasons": " | ".join(row.reasons),
        "decision": decision, "note": note}])
    entry.to_csv(LOG, mode="a", header=not os.path.exists(LOG), index=False)
    st.success(f"Recorded: {decision} for {row.claim_id}")

with st.expander("Audit log"):
    if os.path.exists(LOG):
        st.dataframe(pd.read_csv(LOG), use_container_width=True, hide_index=True)
    else:
        st.write("No decisions recorded yet.")
