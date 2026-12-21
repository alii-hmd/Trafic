"""Descriptive statistics and per-junction breakdowns."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from app_core.paths import MATCHED_CORE, MATCHED_ISOLATED
from app_core.results import (
    RunRecord,
    cumulative_series,
    junction_frame,
    load_run,
    load_steps,
    provenance_checks,
    run_status,
)
from app_core.ui import citation_line, dataframe, info_note, line_chart, page_header, section_card

RUN_PATHS = [
    *MATCHED_ISOLATED.values(),
    MATCHED_CORE["baseline"],
    MATCHED_CORE["gapout"],
]


@st.cache_data(show_spinner=False)
def _load(path: str):
    return load_run(path)


page_header(
    "Statistics",
    "Descriptive statistics from saved artifacts. There is one seed per controller, so no confidence interval or significance claim is made.",
    "query_stats",
    (("Descriptive only", "violet"), ("Per-junction aware", "blue")),
)

runs = [run for run in (_load(str(path)) for path in RUN_PATHS) if run is not None]
if not runs:
    st.warning("No result artifacts are available.")
    st.stop()

selected = st.selectbox(
    "Artifact",
    runs,
    format_func=lambda run: f"{run.name} — {run.path.parent.parent.name}",
    key="statistics_run",
)
assert isinstance(selected, RunRecord)
status, color = run_status(selected)
st.badge(status, color=color, icon=":material/fact_check:")  # type: ignore[arg-type]
checks = provenance_checks(selected)
if checks:
    st.warning("Not matched: " + "; ".join(checks))

with section_card("Summary metrics", "Values in summary.json are produced by src/evaluation/metrics.py."):
    metrics = selected.metrics
    summary_table = pd.DataFrame(
        [
            {"Metric": label, "Value": value}
            for key, label in (
                ("waiting_total_s", "Total waiting (s)"),
                ("mean_waiting_s_per_arrival", "Mean waiting per arrival (s/veh)"),
                ("co2_total_mg", "CO2 (mg)"),
                ("fuel_total_mg", "Fuel (mg)"),
                ("co_total_mg", "CO (mg)"),
                ("nox_total_mg", "NOx (mg)"),
                ("mean_halting_vehicles", "Mean halted vehicles (veh)"),
                ("arrived_vehicles", "Arrived vehicles"),
                ("departed_vehicles", "Departed vehicles"),
                ("unfinished_vehicles", "Unfinished vehicles"),
            )
            for value in [metrics.get(key)]
            if value is not None
        ]
    )
    dataframe(summary_table, alt="Summary metric values for the selected artifact")

steps = load_steps(selected)
if not steps.empty:
    with section_card("Per-step descriptive statistics", "Steps are per-second values; masses are not cumulative in steps.csv."):
        numeric = steps.select_dtypes(include="number")
        describe = numeric.describe().T.reset_index().rename(columns={"index": "Column"})
        dataframe(describe, alt="Mean, standard deviation, and quantiles of per-step metrics")

    metric = st.selectbox(
        "Cumulative series",
        ["waiting_increment_s", "co2_mg", "fuel_mg", "co_mg", "nox_mg"],
        format_func=lambda value: value.replace("_", " "),
        key="statistics_cumulative_metric",
    )
    with section_card("Cumulative curve", "Summing the per-step column reconstructs the episode total."):
        line_chart(
            steps,
            y_label="Cumulative " + metric.replace("_", " "),
            alt=f"Cumulative {metric.replace('_', ' ')} over the simulation for {selected.name}",
            cumulative=True,
        )

junction_table = junction_frame(selected)
if not junction_table.empty:
    with section_card("Per-junction metrics", "Compare gap-out against a matched two-junction baseline junction by junction."):
        dataframe(junction_table, alt="Per-junction waiting, emissions, queue, and throughput metrics")
        compare = st.checkbox("Overlay junctions from this artifact", key="statistics_junction_overlay")
        if compare:
            series = pd.DataFrame()
            for name in junction_table["Junction"]:
                frame = load_steps(selected, junction=str(name))
                if frame.empty:
                    continue
                column = "waiting_increment_s"
                part = frame[["time_s", column]].rename(columns={column: str(name)})
                part[str(name)] = part[str(name)].cumsum()
                series = part if series.empty else series.merge(part, on="time_s", how="outer")
            line_chart(
                series,
                y_label="Cumulative waiting (s)",
                alt="Cumulative waiting over time for each junction in the selected artifact",
            )

info_note(
    "In multi-junction CSVs, the `ALL` row is a sum of per-junction waiting and emission fields, "
    "but its arrival/departure counts use whole-network vehicle IDs. Do not reconcile those counts "
    "by adding junction rows; use the per-junction summaries for equity-style comparisons."
)
citation_line("sumo", "traci")
