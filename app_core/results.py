"""Load result artifacts and decide which runs may be compared fairly."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

import pandas as pd

from app_core.paths import RESULTS_DIR, ROOT, display_path, result_steps, result_summary

SCENARIO_LABELS = {
    "single_lane": "Single lane",
    "connected_corridor": "Connected corridor",
}
NON_MATCHED_SCENARIOS = frozenset(SCENARIO_LABELS)

METRIC_LABELS = {
    "waiting_total_s": "Total halted waiting (s)",
    "mean_waiting_s_per_arrival": "Mean waiting per arrival (s/veh)",
    "co2_total_mg": "CO2 (kg)",
    "fuel_total_mg": "Fuel (kg)",
    "co_total_mg": "CO (g)",
    "nox_total_mg": "NOx (g)",
    "mean_halting_vehicles": "Mean halted vehicles (veh)",
    "mean_vehicles_present": "Mean present vehicles (veh)",
}


@dataclass(frozen=True)
class RunRecord:
    path: Path
    payload: dict[str, Any]

    def __hash__(self) -> int:
        """Hash by artifact identity so records work in caches and widgets."""
        fingerprint = json.dumps(self.payload, sort_keys=True, default=str)
        return hash((str(self.path), fingerprint))

    @property
    def name(self) -> str:
        controller = self.controller.get("name")
        if controller:
            return str(controller)
        return self.path.parent.name or self.path.name

    @property
    def metrics(self) -> dict[str, Any]:
        value = self.payload.get("metrics", {})
        return value if isinstance(value, dict) else {}

    @property
    def controller(self) -> dict[str, Any]:
        value = self.payload.get("controller", {})
        return value if isinstance(value, dict) else {}

    @property
    def provenance(self) -> dict[str, Any]:
        value = self.payload.get("provenance", {})
        return value if isinstance(value, dict) else {}


def hash_file(path: Path) -> str:
    """Return the SHA-256 of a file."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(65536), b""):
            digest.update(block)
    return digest.hexdigest()


def expected_hashes(scenario: str) -> dict[str, str]:
    """Return current input hashes for a matched isolated or multi-junction run."""
    if scenario == "multi":
        directory = ROOT / "sumo/multi"
        net_name = "two_intersections.net.xml"
        cfg_name = "two_intersections.sumocfg"
    elif scenario == "isolated":
        directory = ROOT / "sumo/isolated"
        net_name = "intersection.net.xml"
        cfg_name = "intersection.sumocfg"
    else:
        raise ValueError(f"unknown scenario: {scenario}")
    return {
        "routes.rou.xml": hash_file(directory / "routes.rou.xml"),
        net_name: hash_file(directory / net_name),
        cfg_name: hash_file(directory / cfg_name),
    }


def load_run(out_dir: str | Path) -> RunRecord | None:
    """Load one summary.json, returning None when it does not exist or is invalid."""
    path = result_summary(out_dir)
    if not path.is_file():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(payload, dict):
        return None
    return RunRecord(path.parent, payload)


def discover_runs(root: str | Path = RESULTS_DIR) -> list[RunRecord]:
    """Find every summary.json under a results directory."""
    base = Path(root)
    if not base.exists():
        return []
    runs: list[RunRecord] = []
    for path in sorted(base.glob("**/summary.json")):
        run = load_run(path.parent)
        if run is not None:
            runs.append(run)
    return runs


def _scenario_for(record: RunRecord) -> str:
    """Identify the scenario from metadata and provenance before path tokens.

    Result directories can be renamed, so the SUMO configuration path is the
    reliable evidence. Path text is only a fallback for older artifacts.
    """
    declared = str(record.controller.get("scenario", "")).strip().lower()
    if declared in SCENARIO_LABELS:
        return declared
    sumocfg = str(record.provenance.get("sumocfg", "")).replace("\\", "/").lower()
    path = str(record.path).replace("\\", "/").lower()
    text = f"{sumocfg} {path}"
    if "single_lane" in text:
        return "single_lane"
    if "connected_corridor" in text:
        return "connected_corridor"
    if "two_intersections" in text or "two-intersections" in text or "/multi/" in text:
        return "multi"
    return "isolated"


def provenance_checks(record: RunRecord) -> list[str]:
    """Return human-readable reasons why a run is not matched clean evidence."""
    checks: list[str] = []
    path_text = str(record.path).replace("\\", "/").lower()
    if "gui" in path_text or "gui" in str(record.controller.get("name", "")).lower():
        checks.append("GUI run: visualisation delay changes wall-clock behaviour")
    metrics = record.metrics
    simulated_s = float(metrics.get("simulated_s", 0) or 0)
    if simulated_s < 899.9:
        checks.append(f"duration {simulated_s:g} s is not the matched 900 s protocol")
    steps = float(metrics.get("steps", 0) or 0)
    if steps and steps < 899.9:
        checks.append(f"only {steps:g} recorded steps")

    scenario = _scenario_for(record)
    if scenario in NON_MATCHED_SCENARIOS or "/scenarios/" in path_text:
        label = SCENARIO_LABELS.get(scenario, "scenario")
        checks.append(f"{label} run: excluded from the matched core")
        return checks
    if not record.provenance:
        checks.append("summary has no provenance block")
        return checks
    hashes = record.provenance.get("files_sha256", {})
    if not isinstance(hashes, dict) or not hashes:
        checks.append("provenance has no input hashes")
        return checks
    try:
        expected = expected_hashes(scenario)
    except ValueError as exc:
        checks.append(str(exc))
        return checks
    for name, wanted in expected.items():
        if name in hashes and hashes[name] != wanted:
            checks.append(f"{name} hash differs from current project input")
    if "routes.rou.xml" not in hashes:
        checks.append("route hash is missing")
    if "wall_clock_s" not in record.payload:
        checks.append("wall-clock provenance is missing")
    return checks


def run_status(record: RunRecord) -> tuple[str, str]:
    """Return a badge label and color for the run's evidence tier."""
    name = str(record.controller.get("name", "")).lower()
    path_text = str(record.path).replace("\\", "/").lower()
    if "gui" in path_text or "gui" in name:
        return "GUI demo", "orange"
    if "heuristic" in name:
        return "Heuristic demo", "orange"
    if "qcf" in name or "planned" in name:
        return "Planned", "violet"
    scenario = _scenario_for(record)
    if scenario in NON_MATCHED_SCENARIOS or "/scenarios/" in path_text:
        return "Scenario check", "violet"
    checks = provenance_checks(record)
    if checks:
        return "Not matched", "orange"
    return "Matched 900 s", "green"


def comparison_frame(runs: Iterable[RunRecord]) -> pd.DataFrame:
    """Return a compact table suitable for the comparison and statistics pages."""
    rows: list[dict[str, Any]] = []
    for record in runs:
        metrics = record.metrics
        status, _ = run_status(record)
        rows.append(
            {
                "Run": record.name,
                "Objective": str(record.controller.get('objective', 'n/a')),
                "Evidence": status,
                "Scenario": SCENARIO_LABELS.get(
                    _scenario_for(record),
                    "Two junctions" if _scenario_for(record) == "multi" else "Isolated",
                ),
                "Duration (s)": metrics.get("simulated_s"),
                "Seed": record.provenance.get("seed", 1),
                "Waiting (s)": _number(metrics.get("waiting_total_s")),
                "Wait/arrival (s/veh)": _number(metrics.get("mean_waiting_s_per_arrival")),
                "CO2 (kg)": _kilograms(metrics.get("co2_total_mg")),
                "Fuel (kg)": _kilograms(metrics.get("fuel_total_mg")),
                "Arrived": metrics.get("arrived_vehicles"),
                "Departed": metrics.get("departed_vehicles"),
                "Unfinished": metrics.get("unfinished_vehicles"),
                "Checks": "; ".join(provenance_checks(record)) or "none",
                "Artifact": display_path(record.path / "summary.json"),
            }
        )
    return pd.DataFrame(rows)


def junction_frame(record: RunRecord) -> pd.DataFrame:
    """Return per-junction metrics when the summary has them."""
    junctions = record.payload.get("junctions", {})
    if not isinstance(junctions, dict):
        return pd.DataFrame()
    rows: list[dict[str, Any]] = []
    for name, bundle in junctions.items():
        metrics = bundle.get("metrics", {}) if isinstance(bundle, dict) else {}
        rows.append(
            {
                "Junction": name,
                "Waiting (s)": _number(metrics.get("waiting_total_s")),
                "Wait/arrival (s/veh)": _number(metrics.get("mean_waiting_s_per_arrival")),
                "CO2 (kg)": _kilograms(metrics.get("co2_total_mg")),
                "Mean halted (veh)": _number(metrics.get("mean_halting_vehicles")),
                "Arrived": metrics.get("arrived_vehicles"),
                "Departed": metrics.get("departed_vehicles"),
            }
        )
    return pd.DataFrame(rows)


def load_steps(record: RunRecord, junction: str | None = None) -> pd.DataFrame:
    """Load steps.csv, selecting ALL by default for multi-junction artifacts."""
    path = result_steps(record.path)
    if not path.is_file():
        return pd.DataFrame()
    frame = pd.read_csv(path)
    if "junction" in frame.columns:
        choices = [str(value) for value in frame["junction"].dropna().unique()]
        wanted = junction or ("ALL" if "ALL" in choices else choices[0])
        frame = frame[frame["junction"] == wanted].copy()
    numeric = [column for column in frame.columns if column not in {"junction"}]
    for column in numeric:
        frame[column] = pd.to_numeric(frame[column], errors="coerce")
    return frame.reset_index(drop=True)


def metric_series(
    records: Iterable[RunRecord], metric: str, junction: str | None = None
) -> pd.DataFrame:
    """Return a wide time series frame for ECharts."""
    out = pd.DataFrame()
    for record in records:
        frame = load_steps(record, junction)
        if frame.empty or "time_s" not in frame.columns or metric not in frame.columns:
            continue
        series = frame[["time_s", metric]].rename(columns={metric: record.name})
        out = series if out.empty else out.merge(series, on="time_s", how="outer")
    return out.sort_values("time_s").reset_index(drop=True)


def cumulative_series(
    records: Iterable[RunRecord], metric: str, junction: str | None = None
) -> pd.DataFrame:
    """Return cumulative sums for per-step mass or waiting columns."""
    out = pd.DataFrame()
    for record in records:
        frame = load_steps(record, junction)
        if frame.empty or "time_s" not in frame.columns or metric not in frame.columns:
            continue
        series = frame[["time_s", metric]].copy()
        series[record.name] = series[metric].cumsum()
        series = series[["time_s", record.name]]
        out = series if out.empty else out.merge(series, on="time_s", how="outer")
    return out.sort_values("time_s").reset_index(drop=True)


def _number(value: Any) -> float | None:
    try:
        return round(float(value), 3) if value is not None else None
    except (TypeError, ValueError):
        return None


def _kilograms(value: Any) -> float | None:
    number = _number(value)
    return None if number is None else round(number / 1_000_000, 3)
