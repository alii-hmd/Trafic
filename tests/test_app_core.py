"""Pure-logic tests for the dashboard helper layer."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from app_core.commands import (
    build_command,
    build_gui_command,
    build_scenario_command,
    build_scenario_gui_command,
    preview,
)
from app_core.paths import ROOT
from app_core.process import log_path_for
from app_core.results import (
    RunRecord,
    comparison_frame,
    expected_hashes,
    hash_file,
    load_run,
    provenance_checks,
    run_status,
)


@pytest.fixture
def artifact_dir() -> Path:
    """Give artifact tests a writable path inside the project root."""
    path = ROOT / "results/.pytest-artifacts"
    if path.exists():
        shutil.rmtree(path)
    path.mkdir(parents=True)
    yield path
    shutil.rmtree(path, ignore_errors=True)


def make_record(
    path: Path,
    *,
    name: str = "gapout",
    scenario: str | None = None,
    simulated_s: float = 900.0,
    steps: int = 900,
    sumocfg: str = "sumo/multi/two_intersections.sumocfg",
) -> RunRecord:
    controller: dict[str, object] = {"name": name}
    if scenario is not None:
        controller["scenario"] = scenario
    payload = {
        "controller": controller,
        "metrics": {"simulated_s": simulated_s, "steps": steps},
        "provenance": {"sumocfg": sumocfg, "files_sha256": {"routes.rou.xml": "stub"}},
        "wall_clock_s": 1.0,
    }
    return RunRecord(path, payload)


def test_run_record_is_hashable() -> None:
    record = make_record(Path("summary.json"))
    assert isinstance(hash(record), int)


def test_scenario_artifacts_are_not_matched_evidence(tmp_path: Path) -> None:
    record = make_record(
        tmp_path / "summary.json",
        scenario="connected_corridor",
        sumocfg="sumo/connected_corridor/connected_corridor.sumocfg",
    )
    assert run_status(record) == ("Scenario check", "violet")
    checks = provenance_checks(record)
    assert any("excluded from the matched core" in check for check in checks)
    assert not any("hash differs" in check for check in checks)
    frame = comparison_frame([record])
    assert frame.loc[0, "Scenario"] == "Connected corridor"


def test_gui_runs_are_labeled_before_hash_checks(tmp_path: Path) -> None:
    record = make_record(tmp_path / "gapout-gui" / "summary.json", name="gapout-gui")
    assert run_status(record) == ("GUI demo", "orange")
    assert any("GUI run" in check for check in provenance_checks(record))


def test_missing_provenance_stops_hash_checks(tmp_path: Path) -> None:
    record = RunRecord(
        tmp_path / "summary.json",
        {"controller": {"name": "a2c"}, "metrics": {"simulated_s": 900, "steps": 900}},
    )
    checks = provenance_checks(record)
    assert "summary has no provenance block" in checks
    assert not any("hash differs" in check for check in checks)


def test_expected_hashes_match_current_matched_inputs() -> None:
    for scenario, directory, net_name, cfg_name in (
        ("isolated", "sumo/isolated", "intersection.net.xml", "intersection.sumocfg"),
        ("multi", "sumo/multi", "two_intersections.net.xml", "two_intersections.sumocfg"),
    ):
        expected = expected_hashes(scenario)
        base = ROOT / directory
        assert expected["routes.rou.xml"] == hash_file(base / "routes.rou.xml")
        assert expected[net_name] == hash_file(base / net_name)
        assert expected[cfg_name] == hash_file(base / cfg_name)


def test_load_run_returns_none_for_invalid_json(artifact_dir: Path) -> None:
    (artifact_dir / "summary.json").write_text("{broken", encoding="utf-8")
    assert load_run(artifact_dir) is None


def test_headless_commands_use_existing_scripts() -> None:
    baseline = build_command("baseline", {"seed": 1})
    assert baseline[1].endswith("run_baseline.py")
    assert "--seed" in baseline and "1" in baseline

    scenario = build_scenario_command("single_lane", {"controller": "gapout", "seed": 2})
    text = preview(scenario).replace('\\','/')
    assert "configs/single_lane.yaml" in text
    assert "run_scenario.py" in preview(scenario)


def test_gui_commands_use_sumocfg_for_baseline() -> None:
    baseline = build_gui_command("baseline", {"seed": 1, "steps": 300, "delay_ms": 50})
    assert "--sumocfg" in baseline
    assert "--config" not in baseline
    assert "--out" not in baseline

    scenario = build_scenario_gui_command(
        "connected_corridor",
        {"controller": "gapout", "seed": 1, "steps": 300, "delay_ms": 50},
    )
    text = preview(scenario).replace('\\','/')
    assert "run_scenario_gui.py" in text
    assert "configs/connected_corridor.yaml" in text
    assert "--window-size" not in scenario


def test_log_path_is_project_relative() -> None:
    path = log_path_for("scenario-single_lane-gapout", 1)
    assert path == ROOT / "results/gui-logs/scenario-single_lane-gapout-seed-1.log"


def test_expected_hashes_rejects_scenario_names() -> None:
    with pytest.raises(ValueError, match="unknown scenario"):
        expected_hashes("single_lane")


def test_summary_fixture_writes_valid_json(artifact_dir: Path) -> None:
    record = make_record(artifact_dir / "summary.json")
    (artifact_dir / "summary.json").write_text(
        json.dumps(record.payload, indent=2), encoding="utf-8"
    )
    loaded = load_run(artifact_dir)
    assert loaded is not None
    assert loaded.name == "gapout"
