"""A2C page with the exact local reward and fallback boundary."""

import streamlit as st

from app_core.method_ui import render_method_page
from app_core.ui import citation_line, info_note

render_method_page("a2c")

with st.expander("Reward and decision boundary in this repository"):
    st.code("r = -waiting_inc - 0.000001 * co2_inc_mg - 0.0000001 * fuel_inc_mg", language="text")
    st.write(
        "State is four queue counts (north, east, south, west). Actions are keep green or end green. "
        "The learned branch can end green after minimum green even when a passage-gap extension is "
        "still live; with no model loaded, the gap-out heuristic decides instead."
    )
    st.caption(
        "scripts/run_a2c.py contains a dead first reward assignment followed by the active reward shown above. "
        "The active expression is the one evaluated."
    )
    citation_line("sutton2018", "mesbah2026")

info_note("No trained `results/a2c_model.pt` artifact is tracked, so current summaries use `a2c-demo-heuristic` with `model: null`.")
