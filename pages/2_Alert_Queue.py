import streamlit as st

from src.ui_helpers import alerts_dataframe

st.set_page_config(page_title="Alert Queue — AML Sentinel", layout="wide")
st.title("Alert Queue")

df = alerts_dataframe()
if df.empty:
    st.warning("No alerts. Run `python -m src.pipeline --no-refresh` first.")
    st.stop()

statuses = st.multiselect("Status", sorted(df["status"].unique()),
                          default=[s for s in ("new", "in_review")
                                   if s in set(df["status"])])
min_score = st.slider("Minimum score", 0, 100, 0)
view = df[df["status"].isin(statuses) & (df["score"] >= min_score)]
st.caption(f"{len(view)} alerts")
st.dataframe(view.sort_values("score", ascending=False), hide_index=True,
             use_container_width=True)
st.info("Open **Case Detail** to work an alert.")
