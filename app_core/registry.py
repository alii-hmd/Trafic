"""One registry for every controller shown in the dashboard."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class MethodSpec:
    key: str
    label: str
    icon: str
    category: str
    status: str
    status_color: str
    script: str | None
    default_config: str | None
    default_out: str
    summary: str
    evidence: str
    controls: tuple[str, ...] = field(default_factory=tuple)
    citations: tuple[str, ...] = field(default_factory=tuple)
    gui_script: str | None = None


METHODS: dict[str, MethodSpec] = {
    "baseline": MethodSpec(
        key="baseline",
        label="Fixed-program baseline",
        icon="schedule",
        category="Classical control",
        status="Clean core",
        status_color="green",
        script="scripts/run_baseline.py",
        default_config="configs/intersection.yaml",
        default_out="results/evaluation/baseline/nominal/seed-1",
        summary=(
            "Static six-phase program from the network source. It is the reference against "
            "which the isolated adaptive controllers are judged."
        ),
        evidence="900 s, seed 1, current isolated network and route hashes.",
        controls=("config", "seed", "out"),
        citations=("sumo", "traci", "fhwa2008"),
        gui_script="scripts/demo_traci_gui.py",
    ),
    "webster": MethodSpec(
        key="webster",
        label="Webster fixed-time",
        icon="straight",
        category="Classical control",
        status="Clean core",
        status_color="green",
        script="scripts/run_webster.py",
        default_config="configs/intersection.yaml",
        default_out="results/evaluation/webster/nominal/seed-1",
        summary=(
            "One demand-derived cycle is computed before simulation and installed as a "
            "static program. Flow overrides and all Webster bounds are exposed."
        ),
        evidence="900 s, seed 1, current isolated route hash, C=40 s, greens 14/14 s.",
        controls=("config", "seed", "out", "flow", "dry_run"),
        citations=("webster1958", "fhwa2008", "sumo"),
        gui_script="scripts/run_webster_gui.py",
    ),
    "gapout": MethodSpec(
        key="gapout",
        label="Gap-out actuated",
        icon="sensors",
        category="Actuated control",
        status="Clean core",
        status_color="green",
        script="scripts/run_gapout.py",
        default_config="configs/two_intersections.yaml",
        default_out="results/evaluation/gapout/two-intersections/seed-1",
        summary=(
            "One Python state machine per junction restarts a passage-gap countdown on "
            "served actuations, bounded by minimum and maximum green."
        ),
        evidence="900 s, seed 1, current two-intersection route/network hashes, two junctions.",
        controls=("config", "seed", "out", "min_green", "unit_extension", "max_green", "dry_run"),
        citations=("fhwa2008", "traci", "sumo"),
        gui_script="scripts/run_gapout_gui.py",
    ),
    "a2c": MethodSpec(
        key="a2c",
        label="A2C / advantage actor-critic",
        icon="psychology",
        category="Actor-critic",
        status="Runnable scaffold (heuristic fallback without model)",
        status_color="orange",
        script="scripts/run_a2c.py",
        default_config="configs/intersection.yaml",
        default_out="results/evaluation/a2c-multi/seed-1",
        summary=(
            "Synchronous advantage actor-critic. Supports mono-objective (waiting) or multi-objective "
            "(waiting + CO2 + fuel) reward and can run on single or multi-intersection configs. "
            "Without a trained .pt model it falls back to the gap-out heuristic."
        ),
        evidence="Runnable scaffold; no trained model artifact is tracked. Results are labeled by objective and provenance.",
        controls=("config", "seed", "out", "train", "episodes", "model", "objective"),
        citations=("sutton2018", "mesbah2026", "sumo"),
        gui_script="scripts/run_a2c_gui.py",
    ),
    "ppo": MethodSpec(
        key="ppo",
        label="PPO / proximal policy optimization",
        icon="model_training",
        category="Actor-critic",
        status="Runnable scaffold (heuristic fallback without model)",
        status_color="orange",
        script="scripts/run_ppo.py",
        default_config="configs/intersection.yaml",
        default_out="results/evaluation/ppo-multi/seed-1",
        summary=(
            "Clipped PPO with the same state/action boundary as A2C. Supports mono/multi-objective reward "
            "and single or multi-intersection configs. Without a trained model it falls back to the gap-out heuristic."
        ),
        evidence="Runnable scaffold; no trained model artifact is tracked. Results are labeled by objective and provenance.",
        controls=("config", "seed", "out", "train", "episodes", "model", "objective"),
        citations=("schulman2017", "sutton2018", "mesbah2026"),
        gui_script="scripts/run_ppo_gui.py",
    ),
    "a3c": MethodSpec(
        key="a3c",
        label="A3C / asynchronous advantage actor-critic",
        icon="hub",
        category="Actor-critic",
        status="Runnable scaffold (minimal local mode)",
        status_color="orange",
        script="scripts/run_a3c.py",
        default_config="configs/intersection.yaml",
        default_out="results/evaluation/a3c-multi/seed-1",
        summary=(
            "Minimal A3C-style scaffold: worker episodes update a shared actor-critic. "
            "Local mode runs workers sequentially for robustness; without a trained model it falls back to the gap-out heuristic."
        ),
        evidence="Runnable script exists; no large-scale async reproduction claimed. Cite Mnih et al. for A3C definition.",
        controls=("config", "seed", "out", "train", "episodes", "model", "objective", "workers"),
        citations=("mnih2016", "sutton2018", "mesbah2026"),
        gui_script=None,
    ),
    "sac": MethodSpec(
        key="sac",
        label="SAC / soft actor-critic",
        icon="blur_on",
        category="Actor-critic",
        status="Runnable scaffold (discrete, synchronous)",
        status_color="orange",
        script="scripts/run_sac.py",
        default_config="configs/intersection.yaml",
        default_out="results/evaluation/sac-multi/seed-1",
        summary=(
            "Small discrete SAC scaffold (entropy-regularized actor + twin Q critics) for keep/end-green control. "
            "Without a trained model it falls back to the gap-out heuristic."
        ),
        evidence="Runnable scaffold only; not a published SAC-TSC reproduction. Reward can be mono (waiting) or multi (waiting+emissions).",
        controls=("config", "seed", "out", "train", "episodes", "model", "objective"),
        citations=("haarnoja2018", "sutton2018", "mesbah2026"),
        gui_script=None,
    ),
    "qcf_esw": MethodSpec(
        key="qcf_esw",
        label="QCF-ESW + adaptive weights",
        icon="deployed_code",
        category="Planned method",
        status="Planned, not runnable",
        status_color="violet",
        script=None,
        default_config=None,
        default_out="results/evaluation/qcf-esw",
        summary=(
            "The thesis target combines a queue-aware critic with entropy-based "
            "switching weights. It is kept outside the clean core until implemented and "
            "verified."
        ),
        evidence="No controller module, training script, or result artifact exists yet.",
        controls=(),
        citations=("mesbah2026", "sutton2018"),
    ),
}

METHOD_ORDER = ("baseline", "webster", "gapout", "a2c", "ppo", "a3c", "sac", "qcf_esw")

OBJECTIVE_MODES = {
    "mono": {
        "label": "Mono-objective",
        "description": "Waiting only: reward = -waiting_increment_s (halted seconds on incoming lanes).",
    },
    "multi": {
        "label": "Multi-objective",
        "description": "Waiting + emissions: reward = -waiting_increment_s - 0.000001*CO2_rate_mg_s - 0.0000001*fuel_rate_mg_s.",
    },
}



def get_method(key: str) -> MethodSpec:
    """Return a method spec, raising a clear error for unknown keys."""
    try:
        return METHODS[key]
    except KeyError as exc:
        raise KeyError(f"unknown method: {key}") from exc
