import streamlit as st

from fairflow.model import metric_dict
from fairflow.recommend import recommendations
from fairflow.simulator import simulate
from fairflow.ui import default_scenario, get_model, ref

st.title("Recommendations")
st.markdown("Plain-language suggestions. Each one names the numbers it rests on. "
            "**The tool recommends; you decide.**")
clean, metrics, raw = get_model()
sc = default_scenario(clean, raw)
sim = st.session_state.get("plan_sim") or {k: v for k, v in simulate(raw, sc).items() if k != "earn"}
recs = recommendations(metric_dict(metrics), raw, ref(), sim)
st.session_state.recs = recs
for i, rec in enumerate(recs, 1):
    with st.container(border=True):
        st.markdown(f"**{i}. {rec['title']}**")
        st.write(rec["text"])
        st.caption("Based on: " + "; ".join(rec["cites"]))
st.caption("These are rules-based: each is a condition on your numbers. Change the plan on the Simulator page "
           "and the last recommendation updates.")
