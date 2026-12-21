"""Algorithm comparison page (redone)."""

from __future__ import annotations

import streamlit as st

from app_core.paths import MATCHED_ISOLATED, MATCHED_CORE
from app_core.results import load_run, discover_runs, comparison_frame, run_status, load_steps
from app_core.ui import page_header, section_card, dataframe, bar_chart, line_chart, info_note, citation_line


@st.cache_data(show_spinner=False)
def _load(path: str):
    return load_run(path)


page_header(
    "Compare algorithms",
    "Pick a scenario and objective. The table shows evidence status so demos are never mistaken for matched results.",
    "compare_arrows",
    (("Fair comparison", "green"), ("Mono/Multi", "blue")),
)

c1, c2, c3 = st.columns(3)
scenario = c1.selectbox(
    "Scenario",
    ["Isolated (1 junction)", "Two independent (2 junctions)", "Connected corridor (2 junctions, scenario check)"],
    index=0,
)
objective = c2.selectbox("Objective", ["all", "mono", "multi", "n/a"], index=0)
mode = c3.selectbox("Show", ["Matched core only", "All saved artifacts"], index=0)

runs = []
if scenario.startswith("Isolated"):
    core = [str(p) for p in MATCHED_ISOLATED.values()]
    runs = [r for p in core if (r := _load(p)) is not None]
    if mode == "All saved artifacts":
        for r in discover_runs("results/evaluation"):
            sc = str(r.provenance.get("sumocfg", "")).replace("\\", "/").lower()
            if "sumo/isolated/intersection.sumocfg" in sc and all(r.path != x.path for x in runs):
                runs.append(r)
elif scenario.startswith("Two independent"):
    core = [str(MATCHED_CORE["baseline"]), str(MATCHED_CORE["gapout"])]
    runs = [r for p in core if (r := _load(p)) is not None]
    if mode == "All saved artifacts":
        for r in discover_runs("results/evaluation"):
            sc = str(r.provenance.get("sumocfg", "")).replace("\\", "/").lower()
            if ("two_intersections" in sc or "/multi/" in sc) and all(r.path != x.path for x in runs):
                runs.append(r)
else:
    runs = discover_runs("results/scenarios/connected_corridor")
    if mode == "Matched core only":
        runs = [r for r in runs if str(r.controller.get("name", "")) in {"baseline", "gapout"}]

if objective != "all":
    runs = [r for r in runs if str(r.controller.get("objective", "n/a")) == objective]

if not runs:
    st.warning("No artifacts found for this selection. Run a scenario from 'Scenarios & SUMO GUI' first.")
    st.stop()

table = comparison_frame(runs)
with section_card("Results table", "Evidence status is computed from provenance/hash/duration/seed (see app_core/results.py)."):
    dataframe(table[["Run", "Objective", "Evidence", "Scenario", "Duration (s)", "Waiting (s)", "Wait/arrival (s/veh)", "CO2 (kg)", "Arrived", "Unfinished", "Checks"]], alt="Comparison table")

with section_card("Charts", "Lower waiting is better. Compare only rows with the same scenario and matched evidence."):
    chart_rows = table.copy()
    bar_chart(chart_rows, category="Run", value="Waiting (s)", alt="Waiting by run")
    bar_chart(chart_rows, category="Run", value="CO2 (kg)", alt="CO2 by run")

with section_card("Cumulative waiting over time (selected runs)", "Uses steps.csv. For multi-junction runs, ALL row is shown."):
    options = {f"{r.name} [{r.controller.get('objective','n/a')}] ({run_status(r)[0]})": r for r in runs}
    selected = st.multiselect("Runs to plot", list(options.keys()), default=list(options.keys())[:4])
    if selected:
        out = None
        for label in selected:
            r = options[label]
            steps = load_steps(r)
            if steps.empty or "waiting_increment_s" not in steps.columns:
                continue
            s = steps[["time_s", "waiting_increment_s"]].copy()
            s[r.name] = s["waiting_increment_s"].cumsum()
            s = s[["time_s", r.name]]
            out = s if out is None else out.merge(s, on="time_s", how="outer")
        if out is not None:
            line_chart(out.sort_values("time_s"), y_label="Cumulative waiting (s)", alt="Cumulative waiting comparison", cumulative=False)
        else:
            st.info("No steps.csv data available for the selected runs.")

info_note(
    "Fairness rule: do not rank by raw RL reward. Use matched scenario/config/seed/duration and report waiting + emissions + throughput. "
    "The connected corridor is a scenario/progression check unless you create a dedicated matched baseline artifact for it."
)
citation_line("sumo", "traci", "fhwa2008", "webster1958", "sutton2018", "mnih2016", "schulman2017", "haarnoja2018")
