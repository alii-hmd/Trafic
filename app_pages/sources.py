"""Bibliography, source map, and environment provenance for the dashboard."""

from __future__ import annotations

import os
import platform
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

from app_core.citations import SOURCE_MAP, citation_table
from app_core.ui import citation_line, dataframe, page_header, section_card

page_header(
    "Sources & change map",
    "Every dashboard claim is tied to repository code, a result artifact, or a real external source. GitHub repositories are not used as evidence.",
    "menu_book",
    (("Citations", "blue"), ("Change map", "violet")),
)

with section_card("Bibliography", "The source line shown on each evidence page resolves to one of these entries."):
    dataframe(
        citation_table(),
        alt="Bibliography table with authors, year, title, venue, supported claim, and link",
        height=420,
    )
    citation_line("webster1958", "sumo", "traci", "mesbah2026", "sutton2018", "mnih2016", "schulman2017", "haarnoja2018", "fhwa2008")

with section_card("Dashboard change → source", "This is the live version of notes/dashboard-source-map.md."):
    source_rows = pd.DataFrame(
        [
            {
                "Component": row.component,
                "Dashboard change": row.dashboard_change,
                "Project source": row.project_source,
                "External source": row.external_source,
                "Claim": row.claim,
            }
            for row in SOURCE_MAP
        ]
    )
    dataframe(
        source_rows,
        alt="Map of each dashboard component and change to its project and external source",
        height=None,
    )

with section_card("Machine & environment configuration", "Recorded at render time so a dashboard view can be reproduced on the same runtime."):
    try:
        from src.sumo_env import binary_path, binary_version

        sumo_version = binary_version(binary_path("sumo"))
    except Exception as exc:  # pragma: no cover - diagnostic page only
        sumo_version = f"unavailable: {exc}"
    environment = pd.DataFrame(
        [
            {"Setting": "Platform", "Value": platform.platform()},
            {"Setting": "OS", "Value": os.name},
            {"Setting": "Processor", "Value": platform.processor() or "not reported by platform module"},
            {"Setting": "Python", "Value": sys.version.split()[0]},
            {"Setting": "Python executable", "Value": sys.executable},
            {"Setting": "Streamlit", "Value": st.__version__},
            {"Setting": "SUMO binary", "Value": sumo_version},
            {"Setting": "Working directory", "Value": str(Path.cwd())},
        ]
    )
    dataframe(environment, alt="Runtime environment settings including Python, Streamlit, SUMO, and platform")

st.caption(
    "Written notes: `notes/dashboard-source-map.md`, `notes/literature-taxonomy.md`, "
    "`notes/mechanisms.md`, and `notes/metric-selection.md`."
)
