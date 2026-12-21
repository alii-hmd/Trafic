"""Scenario page: one-lane sanity check and coupled corridor diagnostics."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from app_core.commands import (
    build_scenario_command,
    build_scenario_gui_command,
    preview,
    run_headless,
)
from app_core.paths import SCENARIO_PATHS, display_path
from app_core.process import launch_detached, log_path_for, read_log_tail
from app_core.results import (
    RunRecord,
    comparison_frame,
    junction_frame,
    load_run,
    load_steps,
    run_status,
)
from app_core.ui import citation_line, dataframe, diagram, info_note, page_header, section_card

SCENARIOS = {
    "single_lane": {
        "label": "Single lane",
        "config": "configs/single_lane.yaml",
        "sumocfg": "sumo/single_lane/single_lane.sumocfg",
        "note": (
            "One traffic light, one lane per arm, eight explicit links. It checks runner, "
            "phase, and controller wiring with a deliberately small demand."
        ),
        "boundary": "center: north_in_0, east_in_0, south_in_0, west_in_0",
    },
    "connected_corridor": {
        "label": "Connected corridor",
        "config": "configs/connected_corridor.yaml",
        "sumocfg": "sumo/connected_corridor/connected_corridor.sumocfg",
        "note": (
            "Two signalised junctions share an arterial: j1_east_out feeds j2_west_in and "
            "j2_west_out feeds j1_east_in. The static program gives j2 a 47 s offset; "
            "gap-out reinstalls its own program and overrides that offset."
        ),
        "boundary": "j1_center and j2_center, four incoming lanes per junction",
    },
}


@st.cache_data(show_spinner=False)
def _load(path: str) -> RunRecord | None:
    return load_run(path)


page_header(
    "Scenarios",
    "Dedicated SUMO networks for wiring and progression checks. Their artifacts are isolated under results/scenarios/ and are never used as matched comparison evidence.",
    "route",
    (("Sanity checks", "violet"), ("Not matched evidence", "orange")),
)

info_note(
    "Read these numbers as diagnostic outputs only. Each scenario has its own network, routes, "
    "and observation boundary; combining them with the matched 900 s core would mix different "
    "experimental conditions."
)

scenario = st.segmented_control(
    "Scenario",
    list(SCENARIOS),
    format_func=lambda key: SCENARIOS[key]["label"],
    default="single_lane",
    key="scenario_selector",
)
spec = SCENARIOS[scenario]
paths = SCENARIO_PATHS[scenario]

with section_card("Scenario contract", spec["note"]):
    contract = pd.DataFrame(
        [
            {"Setting": "Contract", "Value": spec["config"]},
            {"Setting": "SUMO configuration", "Value": spec["sumocfg"]},
            {"Setting": "Observation boundary", "Value": spec["boundary"]},
            {"Setting": "Artifact root", "Value": f"results/scenarios/{scenario}/"},
        ]
    )
    dataframe(contract, alt=f"Configuration and observation boundary for the {spec['label']} scenario")

if scenario == "single_lane":
    diagram(
        """
        flowchart LR
            N[north_in] --> C((center))
            S[south_in] --> C
            E[east_in] --> C
            W[west_in] --> C
            C --> NO[north_out]
            C --> SO[south_out]
            C --> EO[east_out]
            C --> WO[west_out]
        """,
        "Single-lane sanity check: four incoming arms feed one signalised junction and four outgoing arms",
    )
else:
    diagram(
        """
        flowchart LR
            W1[west_in] --> J1{{j1_center}}
            J1 -->|eastbound| L[corridor_link]
            L --> J2{{j2_center}}
            J2 --> E2[east_out]
            J2 -->|westbound| R[return link]
            R --> J1
            J1 --> W1
        """,
        "Connected corridor: two signalised junctions joined by eastbound and westbound arterial links, with j2 using a 47 s program offset",
    )

records = [record for record in (_load(str(path)) for path in paths.values()) if record is not None]
if not records:
    st.warning("No scenario artifacts are available. Use the headless command below to generate them.")
else:
    with section_card("Artifacts", "Both controllers share this scenario configuration, but the scenario remains separate from the matched core."):
        table = comparison_frame(records)
        dataframe(
            table[
                [
                    "Run",
                    "Evidence",
                    "Scenario",
                    "Duration (s)",
                    "Waiting (s)",
                    "Wait/arrival (s/veh)",
                    "CO2 (kg)",
                    "Artifact",
                ]
            ],
            alt=f"Baseline and gap-out artifacts for the {spec['label']} scenario",
        )
        for record in records:
            label, color = run_status(record)
            st.badge(f"{record.name}: {label}", color=color)  # type: ignore[arg-type]

    selected_name = st.segmented_control(
        "Artifact to inspect",
        ["baseline", "gapout"],
        default="gapout",
        key=f"{scenario}_inspect",
    )
    selected = next((record for record in records if record.name == selected_name), records[0])

    if scenario == "connected_corridor":
        junction = st.segmented_control(
            "Junction",
            list(junction_frame(selected)["Junction"]),
            default="j1_center",
            key="corridor_junction",
        )
    else:
        junction = "ALL"
    steps = load_steps(selected, junction=junction)
    if not steps.empty:
        with section_card(
            "Cumulative waiting",
            f"Diagnostic trace for {selected.name}" + (f" at {junction}" if junction != "ALL" else ""),
        ):
            series = steps[["time_s", "waiting_increment_s"]].rename(
                columns={"waiting_increment_s": selected.name}
            )
            chart = pd.DataFrame()
            for record in records:
                trace = load_steps(record, junction=junction)
                if trace.empty:
                    continue
                part = trace[["time_s", "waiting_increment_s"]].rename(
                    columns={"waiting_increment_s": record.name}
                )
                chart = part if chart.empty else chart.merge(part, on="time_s", how="outer")
            from app_core.ui import line_chart

            line_chart(
                chart,
                y_label="Cumulative waiting (s)",
                alt=f"Cumulative waiting for both controllers in the {spec['label']} scenario",
                cumulative=True,
            )

    junctions = junction_frame(selected)
    if not junctions.empty and scenario == "connected_corridor":
        with section_card("Per-junction diagnostics", "Use junction-level values for coupled-arrival checks; do not reconcile the ALL row's vehicle counts."):
            dataframe(junctions, alt="Per-junction waiting, emissions, queue, and throughput for the selected scenario artifact")

with section_card("Reproduce headlessly", "Runs scenario CLI for all controllers. RL supports mono/multi objective and multi-intersection configs (including connected corridor)."):
    c1, c2, c3 = st.columns([2, 1, 1])
    controller = c1.selectbox("Controller", ["baseline", "gapout", "a2c", "ppo", "a3c", "sac"], index=0, key=f"{scenario}_headless_controller")
    objective = c2.selectbox("Objective (RL)", ["mono", "multi"], index=1, key=f"{scenario}_objective", disabled=controller in {"baseline","gapout"})
    seed = c3.number_input("Seed", min_value=0, value=1, step=1, key=f"{scenario}_seed")
    t1, t2 = st.columns(2)
    train = t1.checkbox("Train RL (needs torch)", key=f"{scenario}_train", disabled=controller in {"baseline","gapout"})
    episodes = t2.number_input("Episodes", min_value=1, value=3, step=1, key=f"{scenario}_episodes", disabled=not train)
    headless_command = build_scenario_command(scenario, {"controller": controller, "seed": int(seed), "steps": 900, "objective": objective, "train": bool(train), "episodes": int(episodes)})
    st.code(preview(headless_command), language="bash")
    if st.button(
        "Run headless scenario",
        icon=":material/play_arrow:",
        key=f"{scenario}_headless_button",
    ):
        with st.spinner(f"Running {controller} on {spec['label']}…"):
            code, output = run_headless(headless_command, timeout_s=240)
        st.session_state[f"{scenario}_last_run"] = {"code": code, "output": output}
        if code == 0:
            st.success("Scenario run completed.")
        else:
            st.error(f"Scenario check exited with code {code}.")
    last = st.session_state.get(f"{scenario}_last_run")
    if last:
        with st.expander("Last scenario output", expanded=False):
            st.code(last.get("output", "") or "(no output)", language="text")

with section_card("Native sumo-gui", "Starts a detached external SUMO GUI process (real simulator). Supports all controllers on multi-intersection scenarios."):
    g1, g2, g3 = st.columns(3)
    gui_controller = g1.selectbox("GUI controller", ["baseline", "gapout", "a2c", "ppo", "a3c", "sac"], index=1, key=f"{scenario}_gui_controller")
    gui_objective = g2.selectbox("Objective (RL)", ["mono", "multi"], index=1, key=f"{scenario}_gui_objective", disabled=gui_controller in {"baseline","gapout"})
    window_size = g3.text_input("Window W,H", value="", key=f"{scenario}_gui_window").strip()
    gui_cols = st.columns(3)
    steps = gui_cols[0].number_input("Steps", min_value=1, value=300, step=50, key=f"{scenario}_gui_steps")
    delay_ms = gui_cols[1].number_input("Delay (ms/step)", min_value=0, value=50, step=10, key=f"{scenario}_gui_delay")
    gui_seed = gui_cols[2].number_input("Seed (GUI)", min_value=0, value=1, step=1, key=f"{scenario}_gui_seed")
    gui_command = build_scenario_gui_command(
        scenario,
        {"controller": gui_controller, "seed": int(gui_seed), "steps": int(steps), "delay_ms": int(delay_ms), "window_size": window_size, "objective": gui_objective},
    )
    st.code(preview(gui_command), language="bash")
    if st.button(
        "Launch sumo-gui",
        icon=":material/open_in_new:",
        key=f"{scenario}_gui_button",
    ):
        log_key = f"scenario-{scenario}-{gui_controller}"
        process = launch_detached(gui_command, log_path_for(log_key, 1))
        st.session_state[f"{scenario}_gui_process"] = process
        st.success(f"Launched PID {process.pid}. Log: `{display_path(process.log_path)}`")
    process = st.session_state.get(f"{scenario}_gui_process")
    if process is not None:
        with st.expander("Detached GUI process", expanded=False):
            st.write(f"PID `{process.pid}`")
            st.caption(f"Log: `{display_path(process.log_path)}`")
            st.code(read_log_tail(process.log_path), language="text")

info_note(
    "The connected corridor illustrates coupled arrivals and the effect of installing a controller "
    "program over the network's fixed offset. It is not evidence that one controller is better "
    "than another; that claim belongs to matched, hash-checked comparisons."
)
citation_line("sumo", "traci", "fhwa2008")
