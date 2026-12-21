"""Native SUMO GUI page: detached process model and launcher inventory."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from app_core.paths import ROOT
from app_core.process import read_log_tail
from app_core.registry import METHODS
from app_core.ui import citation_line, diagram, info_note, page_header, section_card

page_header(
    "Native sumo-gui",
    "The dashboard starts SUMO's own GUI as a separate OS process. It does not embed, replace, or animate a simulation in the browser.",
    "terminal",
    (("Detached process", "blue"), ("No embedded player", "green")),
)

with section_card("Launch model", "Each launch records a PID and appends to a per-method log under results/gui-logs/."):
    diagram(
        """
        flowchart LR
            U[Streamlit button] --> C[Build CLI for existing GUI script]
            C --> P[Detached OS process]
            P --> G[native sumo-gui window]
            P --> L[results/gui-logs/*.log]
            G --> T[TraCI control loop]
        """,
        "Streamlit starts a detached Python process that opens native sumo-gui and writes a log; no animation is rendered in the browser",
    )
    st.code("streamlit run dashboard_web.py", language="bash")
    st.caption("Use each controller page's Launch sumo-gui button to start a detached session.")

launchers = pd.DataFrame(
    [
        {
            "Controller": method.label,
            "Script": method.gui_script,
            "Page": f"app_pages/{method.key}.py",
        }
        for method in METHODS.values()
        if method.gui_script
    ]
)
with section_card("Available native GUI scripts", "The fixed baseline uses demo_traci_gui.py; the other launchers are controller-specific."):
    st.dataframe(launchers, hide_index=True, alt="Controller-specific native SUMO GUI launchers")

with section_card("Recent GUI logs", "Logs are diagnostic output only. GUI runs are excluded from matched comparisons."):
    log_dir = ROOT / "results/gui-logs"
    logs = sorted(log_dir.glob("*.log"), key=lambda path: path.stat().st_mtime, reverse=True) if log_dir.exists() else []
    if not logs:
        st.info("No GUI has been launched from this dashboard yet.")
    else:
        selected = st.selectbox("Log file", logs, format_func=lambda path: path.name, key="gui_log_selector")
        st.code(read_log_tail(selected), language="text")

info_note("GUI scripts use 300 s by default and a visible delay per step, so their wall-clock time and route hashes cannot be treated as matched evaluation evidence.")
citation_line("sumo", "traci")
