import plotly.graph_objects as go
import streamlit as st

from fairflow.model import OPTIONAL_FILES, REQUIRED_FILES, baseline, metric_dict, read_upload, validate
from fairflow.ui import badge, load_demo, metric_grid, ref, templates_zip

st.title("FairFlow AI")
st.markdown("**See what you really earn, and price your classes so you can stay in the work without pricing out "
            "the people you most want to serve.** Every number is labeled "
            ":green-background[Observed] (read from your files), :blue-background[Derived] (calculated from them) "
            "or :orange-background[Assumed] (a guess, a default or something you typed in).")

c1, c2 = st.columns([1, 1])
if c1.button("Load demo instructor (Maya)", type="primary", width="stretch"):
    load_demo()
c2.download_button("Download blank templates (.zip)", templates_zip(), "fairflow_templates.zip",
                   "application/zip", width="stretch")

with st.expander("Upload your own files", expanded="data" not in st.session_state):
    st.caption("CSV or Excel. Required: expenses, classes, registrations, instructor_profile. "
               "Optional: prices, client_survey. Replace client names with codes before uploading.")
    ups = {}
    cols = st.columns(3)
    for i, f in enumerate(REQUIRED_FILES + OPTIONAL_FILES):
        label = f + (" (optional)" if f in OPTIONAL_FILES else "")
        ups[f] = cols[i % 3].file_uploader(label, type=["csv", "xlsx"], key=f"up_{f}")
    if st.button("Analyze my files", disabled=not all(ups[f] for f in REQUIRED_FILES)):
        try:
            st.session_state.data = {f: (read_upload(u) if u else None) for f, u in ups.items()}
            st.session_state.source = "Your uploaded files"
            st.session_state.pop("plan", None)
        except Exception:
            st.error("One of your files could not be opened. Please save it as CSV (UTF-8) or .xlsx and try again.")

if "data" not in st.session_state:
    st.info("Load the demo instructor to explore, or upload your files above.")
    st.stop()

clean, problems, warnings = validate(st.session_state.data)
st.caption(f"Showing: **{st.session_state.get('source', '')}**")
for p in problems:
    st.error(p)
if problems:
    st.stop()
for w in warnings:
    st.warning(w)

metrics, raw = baseline(clean)
m = metric_dict(metrics)
r = ref()

st.header("Your baseline")
h, lw = m["hourly"].value, r["living_wage"]
st.markdown(f"#### You earn **${h:.2f} an hour** once prep, travel and admin are counted. "
            f"The local living wage is **${lw:.2f}**.")
metric_grid(metrics)

st.subheader("Where each month's money goes")
space = raw["space"] * raw["n"]
other = raw["per_class_other"] * raw["n"]
fig = go.Figure(go.Waterfall(
    x=["Revenue", "Room rental", "Other per-class costs", "Fixed costs", "Take-home"],
    measure=["absolute", "relative", "relative", "relative", "total"],
    y=[raw["a"] * raw["p"] * raw["n"], -space, -other, -raw["F"], 0],
    text=[f"${v:,.0f}" for v in [raw["a"] * raw["p"] * raw["n"], -space, -other, -raw["F"], raw["E"]]],
    connector={"line": {"color": "#bbb"}}, increasing={"marker": {"color": "#2E7D6B"}},
    decreasing={"marker": {"color": "#C8553D"}}, totals={"marker": {"color": "#264653"}}))
fig.update_layout(height=360, margin=dict(t=10, b=10), yaxis_title="$ per month")
st.plotly_chart(fig, width="stretch")
st.caption(badge("Derived") + " Monthly averages over the months you uploaded.")

st.subheader("Effective hourly earnings vs living wage")
fig2 = go.Figure(go.Bar(x=[h, lw], y=["You (all hours)", "Living wage"], orientation="h",
                        marker_color=["#2E7D6B", "#999"], text=[f"${h:.2f}", f"${lw:.2f}"],
                        textposition="outside"))
fig2.update_layout(height=200, margin=dict(t=10, b=10), xaxis_title="$ per hour")
st.plotly_chart(fig2, width="stretch")
st.caption(badge("Assumed") + f" Hours are self-reported: {raw['H']:.0f} a month. "
           f"Living wage is a reference value you entered (${lw:.2f}).")

with st.expander("Class-by-class economics by format"):
    bf = raw["by_format"][["classes_per_month", "attended", "capacity", "revenue", "space", "contribution"]]
    st.dataframe(bf.rename(columns={"classes_per_month": "classes / month", "attended": "avg attended",
                                    "capacity": "avg capacity", "revenue": "revenue / class",
                                    "space": "room cost / class", "contribution": "contribution / class"}).round(2))
