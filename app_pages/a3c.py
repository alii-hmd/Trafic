"""A3C page."""

import streamlit as st

from app_core.method_ui import render_method_page
from app_core.ui import citation_line, info_note

render_method_page("a3c")

with st.expander("What this implementation means (important)"):
    st.write(
        "This repo includes a minimal A3C-style scaffold (shared actor-critic updated by worker episodes). "
        "For robustness on local Windows/SUMO, the default mode runs worker updates sequentially in isolated SUMO processes. "
        "Do not claim large-scale asynchronous speedup or paper reproduction without a true multi-process shared-gradient runtime."
    )
    citation_line("mnih2016", "sutton2018")

info_note("Supports mono-objective (waiting) and multi-objective (waiting+CO2+fuel) rewards. No trained model is bundled; heuristic fallback is used when no model is loaded.")
