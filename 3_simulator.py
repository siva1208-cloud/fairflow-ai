from dataclasses import replace

import numpy as np
import plotly.graph_objects as go
import streamlit as st

from fairflow.affordability import cai
from fairflow.simulator import Scenario, expected_earnings, lowest_supported_price, max_subsidized_seats, simulate
from fairflow.ui import badge, default_scenario, get_model, ref

st.title("Equity and Sustainability Simulator")
st.markdown("Move any slider. Three things move together: **your earnings**, **how affordable your classes are**, "
            "and **how many seats you can subsidize**.")
clean, metrics, raw = get_model()
r = ref()
base = default_scenario(clean, raw)

c1, c2 = st.columns(2)
with c1:
    st.markdown("**Prices** :orange-background[Assumed]")
    q1 = st.slider("Sustainer price ($)", 0, 60, int(base.q[0]))
    q2 = st.slider("Community price ($)", 0, 50, int(base.q[1]))
    q3 = st.slider("Supported price ($)", 0, 40, int(base.q[2]))
    st.markdown(f"**Tier mix** {badge(base.share_source)}")
    s1 = st.slider("Share choosing Sustainer", 0.0, 1.0, float(round(base.s[0], 2)), 0.05)
    s3 = st.slider("Share choosing Supported", 0.0, 1.0, float(round(base.s[2], 2)), 0.05)
with c2:
    st.markdown("**Schedule** :orange-background[Assumed]")
    cpw = st.slider("Classes per week", 1, 15, int(base.classes_per_week))
    k = st.slider("Sponsored classes per month", 0, 8, int(base.k))
    G = st.slider("Sponsor fee per class ($)", 0, 500, int(base.G), 10)
    m = st.slider("Pay-what-you-can sessions per month", 0, 8, int(base.m))

if s1 + s3 > 1:
    st.warning("Sustainer and Supported shares add up to more than 100%. Community is set to 0% and the shares are rescaled.")
s2 = max(1 - s1 - s3, 0.0)
tot = s1 + s2 + s3 or 1
sc = replace(base, q=(q1, q2, q3), s=(s1 / tot, s2 / tot, s3 / tot), classes_per_week=cpw, k=k, G=G, m=m)
st.session_state.plan = sc
res = simulate(raw, sc)
st.session_state.plan_sim = {k_: v for k_, v in res.items() if k_ != "earn"}

st.divider()
h1, h2, h3 = st.columns(3)
h1.metric("Monthly earnings (middle estimate)", f"${res['p50']:,.0f}",
          f"{res['p50'] - raw['E']:+,.0f} vs today")
h1.caption(f"8 in 10 months: ${res['p10']:,.0f} to ${res['p90']:,.0f}. "
           f"Reaches your ${raw['T']:,.0f} floor **{res['prob_floor']:.0%}** of the time.")
aff = {name: cai(price, r["income"], r["thresholds"]) for name, price in zip(["Sustainer", "Community", "Supported"], sc.q)}
h2.metric("Supported tier affordability", aff["Supported"][1], f"{aff['Supported'][0]:.2f}% of monthly income",
          delta_color="off")
h2.caption(" | ".join(f"{k_}: {v[1]} ({v[0]:.1f}%)" for k_, v in aff.items()))
h3.metric("Subsidized seats per month", f"{res['seats_p50']:.0f}", f"{res['seats_p50'] - raw['S']:+.0f} vs today")
h3.caption(f"8 in 10 months: {res['seats_p10']:.0f} to {res['seats_p90']:.0f} seats.")

# Band chart: earnings across Supported prices
prices = np.linspace(0, max(q2, 1), 15)
bands = [simulate(raw, replace(sc, q=(q1, q2, float(x))), draws=600, seed=2) for x in prices]
fig = go.Figure()
fig.add_trace(go.Scatter(x=np.r_[prices, prices[::-1]], y=np.r_[[b["p90"] for b in bands], [b["p10"] for b in bands][::-1]],
                         fill="toself", fillcolor="rgba(46,125,107,0.18)", line=dict(width=0), name="P10 to P90",
                         hoverinfo="skip"))
fig.add_trace(go.Scatter(x=prices, y=[b["p50"] for b in bands], line=dict(color="#2E7D6B", width=3), name="Middle (P50)"))
fig.add_hline(y=raw["T"], line_dash="dash", line_color="#C8553D", annotation_text=f"Your floor ${raw['T']:,.0f}")
fig.add_vline(x=q3, line_dash="dot", line_color="#555", annotation_text="Your Supported price")
fig.update_layout(height=400, margin=dict(t=20), xaxis_title="Supported price ($)", yaxis_title="Monthly earnings ($)",
                  legend=dict(orientation="h", y=1.08))
st.plotly_chart(fig, width="stretch")
st.caption("The shaded band shows the range we would expect in 8 out of 10 months, given your past attendance and "
           "the tier mix we assumed.")
st.caption(badge("Assumed") + " Assumptions in use: "
           f"tier prices ${q1}/${q2}/${q3} (user-entered); tier shares {sc.s[0]:.0%}/{sc.s[1]:.0%}/{sc.s[2]:.0%} "
           f"({sc.share_source}); attendance per class triangular(min {raw['att_lo']:.0f}, mode {res['mode']:.1f}, "
           f"max {raw['att_hi']:.0f}) from your past classes; tier-mix concentration {sc.conc:.0f} (default); "
           f"pay-what-you-can price triangular($0, $8, $20) (default); sponsor fee ${G} (user-entered); "
           f"floor ${raw['T']:,.0f} (user-entered); income ${r['income']:,} and thresholds "
           f"{r['thresholds'][0]}%/{r['thresholds'][1]}% (reference). 2,000 simulated months.")

st.subheader("Let FairFlow find it")
b1, b2 = st.columns(2)
if b1.button("Lowest Supported price that keeps me at my floor", width="stretch"):
    q, msg = lowest_supported_price(raw, sc)
    (st.success if q is not None else st.warning)(msg)
if b2.button("Most subsidized seats at my floor", width="stretch"):
    best, msg = max_subsidized_seats(raw, sc)
    (st.success if best is not None else st.warning)(msg)
st.caption(f"Expected earnings are used for both answers (${expected_earnings(raw, sc):,.0f} a month with the "
           f"current sliders). Your limits: {raw['kmax']} sponsored classes and {raw['mmax']} pay-what-you-can "
           "sessions a month, from your profile.")
