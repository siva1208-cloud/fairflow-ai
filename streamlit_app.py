"""FairFlow AI - entry point. Deploy this file on Streamlit Community Cloud."""
import streamlit as st

st.set_page_config(page_title="FairFlow AI", page_icon=":material/spa:", layout="wide")

from fairflow.ui import sidebar_reference  # noqa: E402

pages = [
    st.Page("app_pages/1_upload_baseline.py", title="Upload & Baseline", icon=":material/upload_file:", default=True),
    st.Page("app_pages/2_strategies.py", title="Strategies", icon=":material/compare_arrows:"),
    st.Page("app_pages/3_simulator.py", title="Simulator", icon=":material/tune:"),
    st.Page("app_pages/4_recommendations.py", title="Recommendations", icon=":material/lightbulb:"),
    st.Page("app_pages/5_client_page.py", title="Client Page & Plan", icon=":material/description:"),
]
pg = st.navigation(pages)
sidebar_reference()
pg.run()
