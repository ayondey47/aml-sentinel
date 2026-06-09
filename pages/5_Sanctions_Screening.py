import pandas as pd
import streamlit as st

from src.sanctions import load_sdn, screen_name

st.set_page_config(page_title="Sanctions Screening — AML Sentinel", layout="wide")
st.title("Ad-hoc Sanctions Screening")
st.caption("Screens against the OFAC SDN list (committed snapshot; "
           "refreshed on pipeline runs).")


@st.cache_resource
def _sdn():
    return load_sdn()


name = st.text_input("Name to screen", placeholder="e.g. John Smith")
if name:
    matches = screen_name(name, _sdn())
    if not matches:
        st.success("No matches at or above the review threshold.")
    else:
        st.dataframe(pd.DataFrame(matches), hide_index=True,
                     use_container_width=True)
