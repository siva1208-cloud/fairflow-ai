from dataclasses import asdict

import streamlit as st

from fairflow.model import metric_dict
from fairflow.recommend import recommendations
from fairflow.report import client_page_markdown, markdown_to_pdf, pricing_plan_pdf
from fairflow.simulator import simulate
from fairflow.strategies import sliding_scale
from fairflow.ui import context, default_scenario, get_model, ref

st.title("Client page and Pricing Plan")
st.markdown("Built from the plan on the **Simulator** page. The client page is what you publish for your students; "
            "the Pricing Plan is your own record of the numbers and every assumption behind them.")
clean, metrics, raw = get_model()
sc = default_scenario(clean, raw)
teacher = st.text_input("Your name as students know you", "your teacher")
md = client_page_markdown(sc, teacher)

with st.container(border=True):
    st.markdown(md)

c1, c2, c3 = st.columns(3)
c1.download_button("Client page (Markdown)", md, "pricing_page.md", "text/markdown", width="stretch")
c2.download_button("Client page (PDF)", markdown_to_pdf(md), "pricing_page.pdf", "application/pdf",
                   width="stretch")

sim = st.session_state.get("plan_sim") or {k: v for k, v in simulate(raw, sc).items() if k != "earn"}
recs = st.session_state.get("recs") or recommendations(metric_dict(metrics), raw, ref(), sim)
assumptions = sliding_scale(raw, context(), sc.q, sc.s, sc.share_source).assumptions + [
    ("Classes per week", sc.classes_per_week, "Assumed (user-entered)"),
    ("Sponsored classes per month", f"{sc.k} at ${sc.G:,.0f}", "Assumed (user-entered)"),
    ("Pay-what-you-can sessions per month", sc.m, "Assumed (user-entered)"),
    ("PWYC price distribution", "triangular($0, $8, $20)", "Assumed (default)"),
    ("Target monthly take-home (floor)", f"${raw['T']:,.0f}", "Assumed (user-entered)"),
    ("Living wage", f"${ref()['living_wage']:.2f}/h", "Assumed (reference)"),
]
pdf = pricing_plan_pdf(metrics, sc, sim, assumptions, recs, md,
                       instructor=st.session_state.get("source", "Instructor"))
c3.download_button("Full Pricing Plan (PDF)", pdf, "pricing_plan.pdf", "application/pdf", type="primary",
                   width="stretch")
st.caption("FairFlow never asks clients for proof of income and never prices by who someone is. "
           "Levels are self-selected.")
