"""Shared Streamlit helpers: session state, reference inputs, badges."""
import io
import zipfile

import streamlit as st

from model import COLUMNS, baseline, make_demo, metric_dict, validate
from simulator import Scenario
from strategies import Context, survey_shares

TAG_COLOR = {"Observed": "green", "Derived": "blue", "Assumed": "orange"}


def badge(tag):
    base = tag.split(" ")[0]
    return f":{TAG_COLOR.get(base, 'gray')}-background[{tag}]"


def fmt(mt):
    if mt.unit == "%":
        return f"{mt.value:.0%}"
    if mt.value != mt.value:  # NaN
        return "n/a"
    if mt.value == float("inf"):
        return "never"
    if mt.unit.startswith("$"):
        return f"${mt.value:,.2f}" + ("/mo" if mt.unit == "$/mo" else "/h" if mt.unit == "$/h" else "")
    return f"{mt.value:,.1f} {mt.unit}".strip()


def sidebar_reference():
    """Reference values used across pages. Rendered on every page so the values persist."""
    with st.sidebar:
        st.markdown("### Reference values")
        st.caption("These come from public sources, not your files, so they are tagged Assumed. "
                   "Defaults are for the demo teacher in Cook County, IL (ZIP 60608). Change them to your own.")
        st.number_input("Living wage, $/hour (MIT Living Wage Calculator, 1 adult, your county)",
                        min_value=5.0, value=25.44, step=0.5, key="ref_lw",
                        help="Cook County, IL, 1 adult, 0 children: $25.44. Source: MIT Living Wage Calculator, "
                             "livingwage.mit.edu/counties/17031, data updated Feb 15, 2026.")
        st.number_input("Median household income in your ZIP, $/year (Census ACS table B19013)",
                        min_value=10000, value=73366, step=1000, key="ref_inc",
                        help="ZIP 60608 (Pilsen / Bridgeport), Chicago: $73,366. Source: U.S. Census Bureau, "
                             "ACS 2020-2024 5-year estimates, table B19013.")
        st.number_input("HHS poverty guideline, household of 3, $/year",
                        min_value=10000, value=27320, step=100, key="ref_pg",
                        help="2026 HHS poverty guideline, 48 contiguous states and DC, household of 3: $27,320. "
                             "Source: aspe.hhs.gov/poverty-guidelines.")
        c1, c2 = st.columns(2)
        c1.number_input("Accessible up to %", 0.1, 10.0, 1.0, 0.1, key="ref_t1")
        c2.number_input("Stretch up to %", 0.2, 20.0, 2.5, 0.1, key="ref_t2")
        st.divider()
        st.caption("Built by Sivagami Lakshmanan as a Chicago Education Advocacy Cooperative Fellow. "
                   "FairFlow AI provides planning estimates and is not financial, tax, or legal advice. "
                   "Your files stay in this browser session and are never stored.")


def ref():
    s = st.session_state
    return dict(living_wage=s.get("ref_lw", 25.44), income=s.get("ref_inc", 73366),
                poverty_3=s.get("ref_pg", 27320), thresholds=(s.get("ref_t1", 1.0), s.get("ref_t2", 2.5)))


def context():
    r = ref()
    return Context(income=r["income"], income_source="Assumed (user-entered reference)", thresholds=r["thresholds"])


def load_demo():
    st.session_state.data = make_demo()
    st.session_state.source = "Demo instructor: Maya (synthetic data)"
    st.session_state.pop("plan", None)


def get_model():
    """Return (clean, metrics list, raw) or stop the page with a friendly message."""
    data = st.session_state.get("data")
    if data is None:
        st.info("Start on **Upload & Baseline**: load the demo instructor or upload your files.")
        st.stop()
    clean, problems, warnings = validate(data)
    if problems:
        st.error("Your files need a few fixes before FairFlow can run. See **Upload & Baseline**.")
        st.stop()
    metrics, raw = baseline(clean)
    if raw["low_confidence"]:
        st.warning("Low confidence: fewer than 8 weeks of class data. Treat every forecast as a rough guide.")
    return clean, metrics, raw


def default_scenario(clean, raw):
    plan = st.session_state.get("plan")
    if plan is not None:
        return plan
    from affordability import supported_anchor_price
    r = ref()
    p = raw["p"]
    sv = survey_shares(clean.get("client_survey"))
    shares, src, nresp = sv if sv else ((0.2, 0.5, 0.3), "Assumed (default)", 0)
    return Scenario(q=(round(p * 1.4), round(p), round(min(supported_anchor_price(r["poverty_3"], r["thresholds"]), p))),
                    s=shares, classes_per_week=round(raw["n"] / 4.33),
                    k=min(1, raw["kmax"]), G=round(raw["a"] * p / 10) * 10 + 50,
                    m=min(1, raw["mmax"]), conc=50 if nresp > 30 else 20, share_source=src)


def templates_zip():
    demo = make_demo()
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, cols in COLUMNS.items():
            z.writestr(f"{name}.csv", demo[name][cols].head(3).to_csv(index=False))
        z.writestr("README.txt",
                   "FairFlow AI templates. Keep the column names exactly as they are.\n"
                   "Dates as YYYY-MM-DD, months as YYYY-MM, money as plain numbers in US dollars.\n"
                   "Replace client names with codes (e.g. A01) before uploading registrations.\n"
                   "Required: expenses, classes, registrations, instructor_profile. Optional: prices, client_survey.\n")
    return buf.getvalue()


def metric_grid(metrics, cols=4):
    grid = st.columns(cols)
    for i, mt in enumerate(metrics):
        with grid[i % cols]:
            st.metric(mt.label, fmt(mt), help=mt.help or None)
            st.caption(badge(mt.tag))


__all__ = ["badge", "fmt", "sidebar_reference", "ref", "context", "load_demo", "get_model",
           "default_scenario", "templates_zip", "metric_grid", "metric_dict"]
