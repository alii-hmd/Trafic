"""Path helpers shared by the Streamlit pages and the CLI scripts."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS_DIR = ROOT / "results"
CONFIG_DIR = ROOT / "configs"
NOTES_DIR = ROOT / "notes"
SUMO_DIR = ROOT / "sumo"

MATCHED_CORE = {
    "baseline": RESULTS_DIR / "evaluation/baseline/two-intersections/seed-1",
    "baseline_isolated": RESULTS_DIR / "week-01/seed-1",
    "webster": RESULTS_DIR / "evaluation/webster/nominal/seed-1",
    "gapout": RESULTS_DIR / "evaluation/gapout/two-intersections/seed-1",
}
SCENARIO_PATHS = {
    "single_lane": {
        "baseline": RESULTS_DIR / "scenarios/single_lane/baseline/seed-1",
        "gapout": RESULTS_DIR / "scenarios/single_lane/gapout/seed-1",
    },
    "connected_corridor": {
        "baseline": RESULTS_DIR / "scenarios/connected_corridor/baseline/seed-1",
        "gapout": RESULTS_DIR / "scenarios/connected_corridor/gapout/seed-1",
    },
}

MATCHED_ISOLATED = {
    "baseline": RESULTS_DIR / "week-01/seed-1",
    "webster": RESULTS_DIR / "evaluation/webster/nominal/seed-1",
    "a2c_demo": RESULTS_DIR / "evaluation/a2c-demo/nominal/seed-1",
    "ppo_demo": RESULTS_DIR / "evaluation/ppo-demo/nominal/seed-1",
}


def project_path(path: str | Path) -> Path:
    """Resolve a project-relative path without allowing escapes from ROOT."""
    candidate = Path(path)
    resolved = (candidate if candidate.is_absolute() else ROOT / candidate).resolve()
    try:
        resolved.relative_to(ROOT)
    except ValueError as exc:
        raise ValueError(f"path is outside the project: {path}") from exc
    return resolved


def display_path(path: str | Path) -> str:
    """Return a short, forward-slash path for labels and tables."""
    candidate = Path(path)
    try:
        return candidate.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return candidate.as_posix()


def result_summary(out_dir: str | Path) -> Path:
    """Return the summary.json path inside a result directory."""
    return project_path(out_dir) / "summary.json"


def result_steps(out_dir: str | Path) -> Path:
    """Return the steps.csv path inside a result directory."""
    return project_path(out_dir) / "steps.csv"
