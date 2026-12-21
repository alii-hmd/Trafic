"""Build command lines for the existing experiment scripts."""

from __future__ import annotations

import shlex
import subprocess
from pathlib import Path
from typing import Any, Sequence

from app_core.paths import ROOT, project_path
from app_core.registry import get_method


def build_command(method_key: str, options: dict[str, Any]) -> list[str]:
    """Translate dashboard controls into the exact CLI of a project script."""
    method = get_method(method_key)
    if method.script is None:
        raise ValueError(f"{method.label} has no runnable script")
    script = project_path(method.script)
    command = [_python(), str(script)]

    config = options.get("config") or method.default_config
    if config:
        command += ["--config", str(project_path(config))]
    command += ["--seed", str(int(options.get("seed", 1)))]
    out = options.get("out") or method.default_out
    if out:
        command += ["--out", str(project_path(out))]

    if method_key == "webster":
        for flow in options.get("flow", []):
            arm, rate = str(flow).split("=", 1)
            command += ["--flow", f"{arm.strip()}={float(rate):g}"]
        if options.get("dry_run"):
            command.append("--dry-run")
    elif method_key == "gapout":
        for flag, key in (
            ("--min-green", "min_green"),
            ("--unit-extension", "unit_extension"),
            ("--max-green", "max_green"),
        ):
            value = options.get(key)
            if value is not None:
                command += [flag, f"{float(value):g}"]
        if options.get("dry_run"):
            command.append("--dry-run")
    elif method_key in {"a2c", "ppo", "sac", "a3c"}:
        if options.get("objective"):
            command += ["--objective", str(options["objective"])]
        if options.get("train"):
            command.append("--train")
            command += ["--episodes", str(int(options.get("episodes", 5)))]
        if method_key == "a3c":
            command += ["--workers", str(int(options.get("workers", 2)))]
        if options.get("model"):
            command += ["--model", str(project_path(options["model"]))]
    return command


def build_gui_command(method_key: str, options: dict[str, Any]) -> list[str]:
    """Build a detached native sumo-gui launch command."""
    method = get_method(method_key)
    if method.gui_script is None:
        raise ValueError(f"{method.label} has no GUI launcher")
    command = [_python(), str(project_path(method.gui_script))]
    if method_key == "baseline":
        # demo_traci_gui.py takes a SUMO configuration, not the controller YAML.
        command += ["--sumocfg", str(project_path("sumo/isolated/intersection.sumocfg"))]
    else:
        config = options.get("config") or method.default_config
        if config:
            command += ["--config", str(project_path(config))]
    command += ["--seed", str(int(options.get("seed", 1)))]
    out = options.get("out") or method.default_out
    if out and method_key != "baseline":
        command += ["--out", str(project_path(out))]
    command += [
        "--steps",
        str(int(options.get("steps", 300))),
        "--delay-ms",
        str(int(options.get("delay_ms", 50))),
    ]
    if options.get("window_size"):
        command += ["--window-size", str(options["window_size"])]
    if method_key == "webster":
        for flow in options.get("flow", []):
            arm, rate = str(flow).split("=", 1)
            command += ["--flow", f"{arm.strip()}={float(rate):g}"]
    if method_key == "gapout":
        for flag, key in (
            ("--min-green", "min_green"),
            ("--unit-extension", "unit_extension"),
            ("--max-green", "max_green"),
        ):
            value = options.get(key)
            if value is not None:
                command += [flag, f"{float(value):g}"]
    if method_key in {"a2c", "ppo", "sac", "a3c"}:
        if options.get("objective"):
            command += ["--objective", str(options["objective"])]
        if options.get("model"):
            command += ["--model", str(project_path(options["model"]))]
    return command


def build_scenario_command(scenario: str, options: dict[str, Any]) -> list[str]:
    """Build the headless CLI for a configured scenario."""
    command = [
        _python(),
        str(project_path("scripts/run_scenario.py")),
        "--config",
        str(project_path(f"configs/{scenario}.yaml")),
        "--controller",
        str(options.get("controller", "baseline")),
        "--seed",
        str(int(options.get("seed", 1))),
    ]
    if options.get("objective"):
        command += ["--objective", str(options["objective"])]
    if options.get("model"):
        command += ["--model", str(project_path(options["model"]))]
    if options.get("train"):
        command += ["--train", "--episodes", str(int(options.get("episodes", 3)))]
        if str(options.get("controller")) == "a3c":
            command += ["--workers", str(int(options.get("workers", 2)))]
    if options.get("steps") and int(options["steps"]) != 900:
        command += ["--steps", str(int(options["steps"]))]
    return command


def build_scenario_gui_command(scenario: str, options: dict[str, Any]) -> list[str]:
    """Build the detached native GUI CLI for a configured scenario."""
    command = [
        _python(),
        str(project_path("scripts/run_scenario_gui.py")),
        "--config",
        str(project_path(f"configs/{scenario}.yaml")),
        "--controller",
        str(options.get("controller", "baseline")),
        "--seed",
        str(int(options.get("seed", 1))),
        "--steps",
        str(int(options.get("steps", 300))),
        "--delay-ms",
        str(int(options.get("delay_ms", 50))),
    ]
    if options.get("objective"):
        command += ["--objective", str(options["objective"])]
    if options.get("model"):
        command += ["--model", str(project_path(options["model"]))]
    if options.get("window_size"):
        command += ["--window-size", str(options["window_size"])]
    return command


def preview(command: Sequence[str]) -> str:
    """Return a readable command string for the UI and logs."""
    return shlex.join(str(part) for part in command)


def run_headless(
    command: Sequence[str], timeout_s: int | None = 180
) -> tuple[int, str]:
    """Run a headless command and return its return code and combined output."""
    result = subprocess.run(
        [str(part) for part in command],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout_s,
        check=False,
    )
    output = (result.stdout or "") + ("\n" + result.stderr if result.stderr else "")
    return result.returncode, output.strip()


def _python() -> str:
    import sys

    return sys.executable or "python"
