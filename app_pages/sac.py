"""SAC scaffold page."""

import streamlit as st

from app_core.method_ui import render_method_page
from app_core.ui import citation_line, info_note

render_method_page("sac")

with st.expander("SAC boundary in this repository"):
    st.write(
        "This is a small synchronous discrete SAC scaffold (entropy-regularized actor + twin Q critics) for the same keep/end-green decision. "
        "It is not a published SAC-TSC reproduction. Compare only matched configurations; raw reward is not a performance ranking."
    )
    st.code("mono: r = -waiting_inc\nmulti: r = -waiting_inc - 0.000001*CO2_rate - 0.0000001*fuel_rate", language="text")
    citation_line("haarnoja2018", "sutton2018", "mesbah2026")

info_note("SAC can be run on isolated or multi-intersection configs. Without a trained model it falls back to the gap-out heuristic.")
