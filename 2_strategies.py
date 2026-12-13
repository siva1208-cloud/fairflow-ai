import pandas as pd
import plotly.express as px
import streamlit as st

from fairflow import strategies as S
from fairflow.ui import badge, context, default_scenario, get_model

st.title("Pricing strategies")
st.markdown("Four ways to widen access. Each one shows what it does to your earnings, how affordable your classes "
            "are, and how many seats you subsidize, with every assumption listed.")
clean, metrics, raw = get_model()
ctx = context()
sc = default_scenario(clean, raw)

with st.expander("Adjust the strategy settings", expanded=False):
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        st.markdown("**Sliding scale**")
        q1 = st.number_input("Sustainer $", 0.0, 100.0, float(sc.q[0]), 1.0)
        q2 = st.number_input("Community $", 0.0, 100.0, float(sc.q[1]), 1.0)
        q3 = st.number_input("Supported $", 0.0, 100.0, float(sc.q[2]), 1.0)
    with c2:
        st.markdown("**Sponsored classes**")
        k = st.number_input("Classes per month", 0, 20, max(int(sc.k), 1))
        G = st.number_input("Sponsor fee per class $", 0.0, 2000.0, float(sc.G), 10.0)
        token = st.number_input("Attendee token price $", 0.0, 20.0, 0.0, 1.0)
    with c3:
        st.markdown("**Pay-what-you-can**")
        m = st.number_input("Sessions per month", 0, 20, max(int(sc.m), 1))
        mode = st.number_input("Most common payment $", 0.0, 50.0, 8.0, 1.0)
        hi = st.number_input("Highest payment $", 1.0, 100.0, 20.0, 1.0)
    with c4:
        st.markdown("**Intro package**")
        q0 = st.number_input("Intro price $", 0.0, 200.0, 30.0, 1.0)
        j = st.number_input("Classes included", 1, 10, 3)
        newc = st.number_input("New clients per month", 0, 50, 4)
        conv = st.slider("Conversion to follow-on", 0.0, 1.0, 0.25, 0.05)
        follow = st.number_input("Follow-on price per month $", 0.0, 500.0, 96.0, 1.0)

results = [
    S.sliding_scale(raw, ctx, (q1, q2, q3), sc.s, sc.share_source),
    S.community_sponsored(raw, ctx, k, G, token),
    S.pay_what_you_can(raw, ctx, m, 0.0, mode, max(hi, mode)),
    S.intro_package(raw, ctx, q0, j, newc, conv, follow),
]

st.markdown(f"**Today:** you earn **${raw['E']:,.0f} a month** and subsidize about **{raw['S']:.0f} seats**. "
            f"Your floor is **${raw['T']:,.0f}**.")
table = pd.DataFrame([dict(Strategy=r.name, **{"Monthly earnings": r.monthly_earnings,
                                               "Change vs today": r.monthly_earnings - raw["E"],
                                               "Hourly": r.hourly_earnings,
                                               "Subsidized seats / mo": r.subsidized_seats,
                                               "Most accessible tier": r.worst_flag()}) for r in results])
st.dataframe(table.style.format({"Monthly earnings": "${:,.0f}", "Change vs today": "{:+,.0f}",
                                 "Hourly": "${:,.2f}", "Subsidized seats / mo": "{:,.0f}"}),
             hide_index=True, width="stretch")
st.caption(badge("Assumed") + " Every strategy uses at least one assumed input; open each one below to see them.")

fig = px.scatter(table, x="Subsidized seats / mo", y="Monthly earnings", color="Most accessible tier",
                 text="Strategy", color_discrete_map={"Accessible": "#2E7D6B", "Stretch": "#E9A23B",
                                                      "Out of reach": "#C8553D"})
fig.add_hline(y=raw["T"], line_dash="dash", annotation_text="Your floor")
fig.add_hline(y=raw["E"], line_dash="dot", line_color="#999", annotation_text="Today")
fig.update_traces(textposition="top center", marker_size=14)
xs = table["Subsidized seats / mo"]
fig.update_xaxes(range=[xs.min() - 6, xs.max() + 6])
fig.update_layout(height=420, margin=dict(t=20))
st.plotly_chart(fig, width="stretch")

for r in results:
    with st.expander(f"{r.name}: assumptions and affordability"):
        aff = pd.DataFrame([dict(Tier=k, Price=v[0], **{"% of monthly median income (weekly)": v[1]}, Flag=v[2])
                            for k, v in r.affordability.items()])
        st.dataframe(aff.style.format({"Price": "${:,.2f}", "% of monthly median income (weekly)": "{:.2f}%"}),
                     hide_index=True)
        st.markdown(f"Break-even attendance: **{r.breakeven_attendance:.1f} people per class**")
        for n in r.notes:
            st.info(n)
        st.dataframe(pd.DataFrame(r.assumptions, columns=["Assumption", "Value", "Source"]).astype(str),
                     hide_index=True, width="stretch")
