"""PPO page with the exact local update distinction."""

import streamlit as st

from app_core.method_ui import render_method_page
from app_core.ui import citation_line, info_note

render_method_page("ppo")

with st.expander("What differs from local A2C"):
    st.write(
        "PPO uses the same four-queue state and the same active reward as A2C. Its learned branch "
        "ends green when `action == 1 and elapsed >= min_green_s`; the update uses a clipped "
        "surrogate objective. Without a model, it falls back to the same gap-out heuristic and "
        "reproduces the A2C demo numbers."
    )
    st.code("r = -waiting_inc - 0.000001 * co2_inc_mg - 0.0000001 * fuel_inc_mg", language="text")
    citation_line("schulman2017", "sutton2018", "mesbah2026")

info_note("No trained `results/ppo_model.pt` artifact is tracked, so the current summary is a heuristic demo, not a learned PPO result.")
