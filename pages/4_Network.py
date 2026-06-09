from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

from src import config

st.set_page_config(page_title="Network — AML Sentinel", layout="wide")
st.title("Mule Ring Networks")
st.caption("Red = ring members (customers), blue = other customers, "
           "grey squares = external counterparties.")

ring_files = sorted(Path(config.NETWORK_DIR).glob("ring_*.html"))
if not ring_files:
    st.warning("No ring exports found. Run `python -m src.pipeline --no-refresh`.")
    st.stop()

choice = st.selectbox("Detected ring", [f.stem for f in ring_files])
html = (Path(config.NETWORK_DIR) / f"{choice}.html").read_text(encoding="utf-8")
components.html(html, height=650, scrolling=True)
