#!/usr/bin/env python3
"""Streamlit dashboard for the SUMO traffic-signal control thesis project.

Run:
    streamlit run dashboard_web.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

st.set_page_config(
    page_title="TSC Dashboard",
    page_icon=":material/traffic:",
    layout="wide",
    initial_sidebar_state="expanded",
)

PAGES = {
    "Project": [
        st.Page("app_pages/home.py", title="Overview", icon=":material/home:", default=True),
        st.Page("app_pages/comparison.py", title="Compare algorithms", icon=":material/compare_arrows:"),
        st.Page("app_pages/scenarios.py", title="Scenarios & SUMO GUI", icon=":material/route:"),
    ],
    "Algorithms": [
        st.Page("app_pages/baseline.py", title="Fixed baseline", icon=":material/schedule:"),
        st.Page("app_pages/webster.py", title="Webster", icon=":material/straight:"),
        st.Page("app_pages/gapout.py", title="Gap-out actuated", icon=":material/sensors:"),
        st.Page("app_pages/a2c.py", title="A2C", icon=":material/psychology:"),
        st.Page("app_pages/ppo.py", title="PPO", icon=":material/model_training:"),
        st.Page("app_pages/a3c.py", title="A3C", icon=":material/hub:"),
        st.Page("app_pages/sac.py", title="SAC", icon=":material/blur_on:"),
        st.Page("app_pages/qcf_esw.py", title="QCF-ESW (planned)", icon=":material/deployed_code:"),
    ],
    "Evidence": [
        st.Page("app_pages/statistics.py", title="Statistics", icon=":material/query_stats:"),
        st.Page("app_pages/metrics.py", title="Metrics", icon=":material/balance:"),
        st.Page("app_pages/literature.py", title="Literature", icon=":material/science:"),
        st.Page("app_pages/architecture.py", title="Architecture", icon=":material/account_tree:"),
        st.Page("app_pages/sources.py", title="References", icon=":material/menu_book:"),
    ],
}

pg = st.navigation(PAGES, position="sidebar", expanded=True)
pg.run()
