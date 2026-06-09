import json
from pathlib import Path

import pandas as pd
import streamlit as st

from src import config
from src.database import (add_note, fetch_alert, fetch_audit, fetch_notes,
                          set_disposition)
from src.sar import draft_narrative
from src.scoring import Alert
from src.ui_helpers import alerts_dataframe

st.set_page_config(page_title="Case Detail — AML Sentinel", layout="wide")
st.title("Case Detail")

df = alerts_dataframe()
if df.empty:
    st.warning("No alerts. Run the pipeline first.")
    st.stop()

options = (df["fingerprint"] + " — " + df["customer_id"]
           + " (" + df["score"].astype(str) + ")")
choice = st.selectbox("Select alert", options)
fp = choice.split(" — ")[0]
alert = fetch_alert(fp, config.DB_PATH)

cust_path = Path(config.GENERATED_DIR) / "customers.csv"
customers = pd.read_csv(cust_path) if cust_path.exists() else pd.DataFrame()
cust_row = (customers[customers["customer_id"] == alert["customer_id"]]
            if len(customers) else customers)
customer = (cust_row.iloc[0].to_dict() if len(cust_row)
            else {"customer_id": alert["customer_id"],
                  "name": alert["customer_id"]})

c1, c2, c3 = st.columns(3)
c1.metric("Risk score", alert["score"])
c2.metric("Status", alert["status"])
c3.metric("Customer", customer.get("name", "?"))

st.subheader("Evidence")
st.json(json.loads(alert["evidence"]))
if alert["sanctions"]:
    st.error(f"OFAC screening hit: {alert['sanctions']}")

st.subheader("SAR draft")
alert_obj = Alert(alert["customer_id"], alert["score"],
                  json.loads(alert["rule_ids"]), json.loads(alert["evidence"]),
                  json.loads(alert["sanctions"]) if alert["sanctions"] else None)
st.code(draft_narrative(alert_obj, customer), language=None)

st.subheader("Disposition")
with st.form("disposition"):
    new_status = st.selectbox("Set status",
                              ["in_review", "escalated", "closed_no_action"])
    note = st.text_input("Note (optional)")
    if st.form_submit_button("Apply"):
        set_disposition(fp, new_status, "analyst", config.DB_PATH)
        if note:
            add_note(fp, note, "analyst", config.DB_PATH)
        st.rerun()

col_a, col_b = st.columns(2)
with col_a:
    st.subheader("Notes")
    for n in fetch_notes(fp, config.DB_PATH):
        st.text(f"{n['created_at'][:19]} [{n['author']}] {n['note']}")
with col_b:
    st.subheader("Audit trail")
    for a in fetch_audit(fp, config.DB_PATH):
        st.text(f"{a['created_at'][:19]} {a['actor']}: "
                f"{a['from_status']} → {a['to_status']}")
