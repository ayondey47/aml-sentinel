import streamlit as st

from src.ui_helpers import alerts_dataframe

st.set_page_config(page_title="AML Sentinel", page_icon="🛡️", layout="wide")
st.title("🛡️ AML Sentinel — Dashboard")
st.caption("Transaction monitoring, sanctions screening, and case management "
           "on synthetic data with real OFAC lists.")

df = alerts_dataframe()
if df.empty:
    st.warning("No alerts found. Run the pipeline first: "
               "`python -m src.pipeline --no-refresh`")
    st.stop()

open_df = df[df["status"].isin(["new", "in_review"])]
c1, c2, c3, c4 = st.columns(4)
c1.metric("Open alerts", len(open_df))
c2.metric("Escalated", int((df["status"] == "escalated").sum()))
c3.metric("Avg risk score (open)",
          f"{open_df['score'].mean():.0f}" if len(open_df) else "—")
c4.metric("OFAC hits", int((df["sanctions_flag"] == "OFAC").sum()))

st.subheader("Alerts by rule")
rule_counts = df["rules"].str.split(", ").explode().value_counts()
st.bar_chart(rule_counts)

st.subheader("Score distribution")
st.bar_chart(df["score"].round(-1).value_counts().sort_index())

st.subheader("Status breakdown")
st.dataframe(df["status"].value_counts().rename_axis("status")
             .reset_index(name="count"), hide_index=True)
