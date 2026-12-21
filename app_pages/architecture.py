"""Architecture, control flow, and algorithm-modification summary."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from app_core.ui import citation_line, dataframe, diagram, info_note, page_header, section_card

page_header(
    "Architecture",
    "The same simulation boundary produces every artifact; controllers differ only in the decision installed before each TraCI step.",
    "account_tree",
    (("Runner-owned metrics", "blue"), ("Modifications named", "violet")),
)

with section_card("System architecture"):
    diagram(
        """
        flowchart LR
            X[Network + route XML] --> N[netconvert / sumocfg]
            Y[Controller YAML] --> C[Controller config]
            N --> E[src/evaluation/runner.py]
            C --> K[Controller script]
            K --> E
            E --> T[TraCI: SUMO or sumo-gui]
            T --> M[Step observation]
            M --> D[Controller decision]
            D --> T
            E --> S[steps.csv]
            E --> J[summary.json + provenance]
            S --> A[Streamlit evidence pages]
            J --> A
        """,
        "System architecture from network and controller configuration through the runner and TraCI to CSV and JSON artifacts consumed by Streamlit",
    )

with section_card("Per-step control loop"):
    diagram(
        """
        flowchart TD
            A[traci.simulationStep] --> B[Read vehicles on incoming lanes]
            B --> C[Accumulate waiting, halting, emissions]
            C --> D{Controller type}
            D -->|fixed| F[Program installed once]
            D -->|Webster| W[Demand-derived program installed once]
            D -->|gap-out / demo| G[Update green state machine or actor-critic]
            F --> H[Next step]
            W --> H
            G --> H
        """,
        "TraCI control loop: fixed and Webster programs are installed once, while gap-out and actor-critic demos decide during the loop",
    )
    citation_line("sumo", "traci")

with section_card("Algorithm and modification summary"):
    summary = pd.DataFrame(
        [
            {"Method": "Fixed baseline", "Base mechanism": "Static six-phase program", "Modification in this repo": "None; reference implementation", "Evidence tier": "Clean matched core", "Where": "scripts/run_baseline.py"},
            {"Method": "Webster", "Base mechanism": "Webster cycle and split", "Modification in this repo": "Route-derived critical flows, clipped cycle/greens, explicit fallbacks", "Evidence tier": "Clean matched core", "Where": "src/controllers/webster.py"},
            {"Method": "Gap-out", "Base mechanism": "Actuated passage-gap control", "Modification in this repo": "Per-junction Python state machines with min/max green over TraCI", "Evidence tier": "Clean matched core, two junctions", "Where": "src/controllers/gapout.py"},
            {"Method": "A2C demo", "Base mechanism": "Synchronous actor-critic", "Modification in this repo": "Four-queue state, keep/end green action, waiting plus small emission penalties", "Evidence tier": "Heuristic demo until a model is loaded", "Where": "scripts/run_a2c.py"},
            {"Method": "PPO demo", "Base mechanism": "Clipped policy optimization", "Modification in this repo": "Same state/reward as A2C with a different learned update and end-green rule", "Evidence tier": "Heuristic demo until a model is loaded", "Where": "scripts/run_ppo.py"},
            {"Method": "A3C", "Base mechanism": "Asynchronous shared-model workers", "Modification in this repo": "Minimal local A3C-style scaffold (sequential worker updates for robustness)", "Evidence tier": "Runnable scaffold", "Where": "scripts/run_a3c.py"},
            {"Method": "SAC", "Base mechanism": "Maximum-entropy actor-critic (off-policy)", "Modification in this repo": "Small discrete synchronous SAC scaffold for keep/end-green", "Evidence tier": "Runnable scaffold", "Where": "scripts/run_sac.py, src/controllers/sac_agent.py"},
            {"Method": "QCF-ESW", "Base mechanism": "Queue-focused critic with adaptive weights", "Modification in this repo": "Planned only", "Evidence tier": "Planned, excluded", "Where": "notes and roadmap"},
        ]
    )
    dataframe(summary, alt="Algorithm and modification summary with evidence tiers")

info_note("The runner, not the controller, owns metric accumulation. This prevents a controller from changing what is measured.")
