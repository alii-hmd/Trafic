"""Simple project overview."""

from __future__ import annotations

import streamlit as st

from app_core.paths import MATCHED_ISOLATED, MATCHED_CORE
from app_core.results import load_run, run_status
from app_core.ui import page_header, section_card, info_note, citation_line


@st.cache_data(show_spinner=False)
def _run(path: str):
    return load_run(path)


page_header(
    "Traffic Signal Control Dashboard",
    "SUMO/TraCI thesis project: classical controllers, actuated control, and actor-critic RL (A2C/PPO/A3C/SAC) on single and multi-intersection scenarios.",
    "traffic",
    (("SUMO 1.28.0", "blue"), ("Mono/Multi objective", "green"), ("GUI supported", "orange")),
)

c1, c2, c3, c4 = st.columns(4, border=True)
c1.metric("Algorithms", "8", help="Fixed, Webster, Gap-out, A2C, PPO, A3C, SAC, QCF-ESW(planned)")
c2.metric("Scenarios", "4", help="Isolated, two independent, connected corridor, single-lane sanity check")
c3.metric("Objectives", "2", help="Mono: waiting only. Multi: waiting + CO2 + fuel")
c4.metric("GUI", "Native SUMO", help="Detached sumo-gui launch (real simulator window)")

with section_card("How to use", "Keep it simple: pick a page on the left."):
    st.markdown(
        """
- **Compare algorithms**: select scenario/objective and compare saved results.
- **Scenarios & SUMO GUI**: run any algorithm on single/multi-intersection scenarios and launch native SUMO GUI.
- **Algorithm pages**: run/train one algorithm with full controls (config, seed, objective, model, GUI).
- **References**: real papers/docs used (no invented claims).
"""
    )

with section_card("Clean evidence snapshot", "Only matched 900s/seed-1 hash-checked artifacts are treated as clean comparisons."):
    rows = []
    for label, key in [("Fixed baseline", "baseline"), ("Webster", "webster"), ("A2C demo", "a2c_demo"), ("PPO demo", "ppo_demo")]:
        r = _run(str(MATCHED_ISOLATED[key]))
        if r:
            status, _ = run_status(r)
            rows.append({"Run": label, "Waiting (s)": r.metrics.get("waiting_total_s"), "Evidence": status})
    gap = _run(str(MATCHED_CORE["gapout"]))
    if gap:
        rows.append({"Run": "Gap-out (2 junctions)", "Waiting (s)": gap.metrics.get("waiting_total_s"), "Evidence": run_status(gap)[0]})
    if rows:
        st.dataframe(rows, hide_index=True, use_container_width=True)

info_note(
    "Important: RL A2C/PPO/SAC/A3C scaffolds use a gap-out heuristic when no trained .pt model is loaded. "
    "Such runs are demos unless a trained model is produced and evaluated under the same matched protocol."
)
citation_line("sumo", "traci", "webster1958", "sutton2018", "mnih2016", "schulman2017", "haarnoja2018", "fhwa2008")
