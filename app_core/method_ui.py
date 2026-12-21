"""Page renderer shared by the individual controller pages."""

from __future__ import annotations

from typing import Any

import streamlit as st

from app_core.citations import markdown_link
from app_core.commands import build_command, build_gui_command, preview, run_headless
from app_core.paths import display_path
from app_core.process import launch_detached, log_path_for, read_log_tail
from app_core.registry import get_method
from app_core.results import RunRecord, load_run, provenance_checks, run_status
from app_core.ui import citation_line, dataframe, diagram, page_header, status_badge


def render_method_page(method_key: str) -> None:
    """Render controls, command preview, run actions, and results for one method."""
    method = get_method(method_key)
    page_header(
        method.label,
        method.summary,
        method.icon,
        ((method.category, "blue"), (method.status, method.status_color)),  # type: ignore[arg-type]
    )

    with st.container(border=True):
        st.markdown("**Evidence boundary**")
        st.write(method.evidence)
        citation_line(*method.citations)

    if method.script is None:
        st.warning(
            "This page documents the planned method only. No controller, training script, "
            "or artifact exists, so it is excluded from all comparisons."
        )
        _render_planned_diagram(method_key)
        return

    controls = _render_headless_controls(method_key)
    command = build_command(method_key, controls)
    with st.container(border=True):
        st.markdown("**Resolved command**")
        st.code(preview(command), language="bash")
        st.caption("The command invokes the repository script unchanged; the dashboard does not reimplement the controller.")

    run_col, gui_col = st.columns(2, border=True)
    with run_col:
        st.markdown("**Headless evaluation**")
        st.caption("Writes steps.csv and summary.json to the output directory shown above.")
        if st.button(
            "Run headless evaluation",
            icon=":material/play_arrow:",
            key=f"{method_key}_headless_run",
        ):
            with st.spinner(f"Running {method.label} headlessly…"):
                code, output = run_headless(command)
            st.session_state[f"{method_key}_last_run"] = {
                "code": code,
                "output": output,
                "command": preview(command),
            }
            if code == 0:
                st.success("Run completed. Results refreshed below.")
            else:
                st.error(f"Run exited with code {code}.")
    with gui_col:
        st.markdown("**Native sumo-gui**")
        st.caption("Launches the external SUMO GUI in a detached process; nothing is embedded in the browser.")
        if method.gui_script:
            if st.button(
                "Launch sumo-gui",
                icon=":material/open_in_new:",
                key=f"{method_key}_gui_launch",
            ):
                gui_command = build_gui_command(method_key, controls)
                process = launch_detached(
                    gui_command, log_path_for(method_key, int(controls["seed"]))
                )
                st.session_state[f"{method_key}_gui_process"] = process
                st.success(
                    f"Launched PID {process.pid}. Log: `{display_path(process.log_path)}`"
                )
        else:
            st.info("No native GUI launcher is available for this method.")

    _render_last_run(method_key)
    _render_gui_log(method_key)
    _render_result(method_key, str(controls["out"]))


def _render_headless_controls(method_key: str) -> dict[str, Any]:
    method = get_method(method_key)
    with st.container(border=True):
        st.markdown("**Controls**")
        with st.form(f"{method_key}_controls_form"):
            left, right = st.columns(2)
            with left:
                config = st.text_input(
                    "Config file",
                    value=method.default_config or "",
                    disabled=method.default_config is None,
                    key=f"{method_key}_config",
                )
                seed = st.number_input("Seed", min_value=0, value=1, step=1, key=f"{method_key}_seed")
            with right:
                out = st.text_input(
                    "Output directory",
                    value=method.default_out,
                    key=f"{method_key}_out",
                )
                if out.strip() == "":
                    st.caption("Using the script's built-in default output path.")

            options: dict[str, Any] = {"config": config, "seed": seed, "out": out.strip()}

            if "flow" in method.controls:
                st.markdown("**Demand overrides (veh/h)**")
                arms = st.columns(4)
                flows: list[str] = []
                for col, arm in zip(arms, ("north", "east", "south", "west")):
                    rate = col.number_input(
                        arm.title(),
                        min_value=0.0,
                        value=300.0,
                        step=25.0,
                        key=f"{method_key}_flow_{arm}",
                    )
                    if rate != 300.0:
                        flows.append(f"{arm}={rate:g}")
                options["flow"] = flows
            if "dry_run" in method.controls:
                options["dry_run"] = st.checkbox(
                    "Plan-only dry run (no SUMO episode)",
                    key=f"{method_key}_dry_run",
                )
            if "min_green" in method.controls:
                st.markdown("**Gap-out timing overrides (s)**")
                timing_cols = st.columns(3)
                options["min_green"] = timing_cols[0].number_input(
                    "Minimum green", min_value=1.0, value=7.0, step=1.0, key=f"{method_key}_min_green"
                )
                options["unit_extension"] = timing_cols[1].number_input(
                    "Unit extension", min_value=1.0, value=3.0, step=1.0, key=f"{method_key}_unit_extension"
                )
                options["max_green"] = timing_cols[2].number_input(
                    "Maximum green", min_value=7.0, value=60.0, step=1.0, key=f"{method_key}_max_green"
                )
            if "objective" in method.controls:
                st.markdown("**Objective**")
                options["objective"] = st.radio(
                    "Reward objective",
                    options=["mono", "multi"],
                    format_func=lambda v: "Mono-objective (waiting only)" if v == "mono" else "Multi-objective (waiting + CO2 + fuel)",
                    horizontal=True,
                    key=f"{method_key}_objective",
                    help="Mono uses waiting increment only. Multi adds emission/fuel penalties (small weights) to the same waiting term.",
                )
            if "train" in method.controls:
                train_cols = st.columns(4) if "workers" in method.controls else st.columns(3)
                options["train"] = train_cols[0].checkbox(
                    "Train model", key=f"{method_key}_train", help="Requires torch from requirements-train.txt."
                )
                options["episodes"] = train_cols[1].number_input(
                    "Episodes", min_value=1, value=5, step=1, key=f"{method_key}_episodes"
                )
                options["model"] = train_cols[2].text_input(
                    "Model path (.pt)", value="", key=f"{method_key}_model"
                ).strip()
                if "workers" in method.controls:
                    options["workers"] = train_cols[3].number_input(
                        "Workers", min_value=1, value=2, step=1, key=f"{method_key}_workers", help="A3C minimal local mode: sequential worker updates for robustness."
                    )
            if method.gui_script:
                st.markdown("**GUI playback options**")
                gui_cols = st.columns(3)
                options["steps"] = gui_cols[0].number_input(
                    "Steps", min_value=1, value=300, step=50, key=f"{method_key}_gui_steps"
                )
                options["delay_ms"] = gui_cols[1].number_input(
                    "Delay (ms/step)", min_value=0, value=50, step=10, key=f"{method_key}_gui_delay"
                )
                options["window_size"] = gui_cols[2].text_input(
                    "Window W,H", value="", key=f"{method_key}_gui_window"
                ).strip()
            st.form_submit_button("Apply controls", type="tertiary")
    return options


def _render_last_run(method_key: str) -> None:
    key = f"{method_key}_last_run"
    if key not in st.session_state:
        return
    last = st.session_state[key]
    with st.expander("Last run output", expanded=False):
        st.caption(last.get("command", ""))
        st.code(last.get("output", "") or "(no output)", language="text")


def _render_gui_log(method_key: str) -> None:
    process = st.session_state.get(f"{method_key}_gui_process")
    if process is None:
        return
    with st.expander("Detached GUI process", expanded=False):
        st.write(f"PID `{process.pid}`")
        st.caption(f"Log: `{display_path(process.log_path)}`")
        st.code(read_log_tail(process.log_path), language="text")


def _render_result(method_key: str, out: str) -> None:
    st.divider()
    st.markdown("**Latest artifact at the selected output path**")
    record = load_run(out) if out else None
    if record is None:
        st.info("No summary.json exists at this path yet. Run the controller to produce one.")
        return
    _show_record(record)


def _show_record(record: RunRecord) -> None:
    status_badge(record)
    metrics = record.metrics
    cols = st.columns(4, border=True)
    cols[0].metric("Waiting", f"{float(metrics.get('waiting_total_s', 0)):,.0f} s", border=True)
    cols[1].metric(
        "Wait / arrival",
        f"{float(metrics.get('mean_waiting_s_per_arrival', 0)):.2f} s",
        border=True,
    )
    cols[2].metric("CO2", f"{float(metrics.get('co2_total_mg', 0)) / 1e6:.3f} kg", border=True)
    cols[3].metric("Arrived", f"{int(metrics.get('arrived_vehicles', 0))}", border=True)

    checks = provenance_checks(record)
    if checks:
        st.warning("Comparability checks:\n\n- " + "\n- ".join(checks))
    else:
        st.success("Current hashes, seed, duration, and provenance are consistent with a matched 900 s run.")

    junctions = record.payload.get("junctions")
    if isinstance(junctions, dict) and junctions:
        from app_core.results import junction_frame

        dataframe(junction_frame(record), alt="Per-junction waiting, emissions, and throughput")
    ctrl = record.controller
    if ctrl:
        with st.expander("Controller metadata"):
            st.json(ctrl)


def _render_planned_diagram(method_key: str) -> None:
    if method_key == "a3c":
        diagram(
            """
            flowchart LR
                A[Worker 1: SUMO + TraCI] --> S[Shared actor-critic parameters]
                B[Worker 2: SUMO + TraCI] --> S
                C[Worker N: SUMO + TraCI] --> S
                S --> U[Asynchronous gradient updates]
                U --> P[Policy used by all workers]
            """,
            "True A3C would use several SUMO workers updating shared actor-critic parameters; this repository has no such worker manager.",
        )
        st.caption(f"Definition: {markdown_link('mnih2016')}. The local {markdown_link('sutton2018')} text defines the shared actor-critic structure.")
    else:
        diagram(
            """
            flowchart LR
                Q[Queue and pressure features] --> C[Critic with queue-focused value]
                E[Entropy of objective weights] --> W[Adaptive weights]
                W --> A[Actor policy]
                C --> A
                A --> G[Green decision]
                G --> Q
            """,
            "Planned QCF-ESW loop: queue features feed a critic while entropy-based adaptive weights influence the actor; nothing here is implemented.",
        )
        st.caption(f"Motivation: {markdown_link('mesbah2026')} reports adaptive weighting and fairness as open actor-critic research topics.")
