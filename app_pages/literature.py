"""Survey taxonomy and literature comparison, kept separate from repository results."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from app_core.ui import citation_line, dataframe, diagram, info_note, page_header, section_card

page_header(
    "Literature & taxonomy",
    "Surveyed actor-critic traffic-signal-control work is shown as literature evidence, never as a result produced by this repository.",
    "science",
    (("Survey-based", "blue"), ("Implementation status explicit", "orange")),
)

with section_card("Taxonomy", "Two axes from the survey: algorithm family and multi-agent coordination mechanism."):
    diagram(
        """
        flowchart TD
            R[Actor-critic TSC] --> A[Advantage-based: A2C / A3C]
            R --> P[Proximal & entropy: PPO / SAC]
            R --> D[Deterministic & twin critics: DDPG / TD3]
            R --> C[Coordination]
            C --> I[Independent learning]
            C --> T[CTDE: centralized training, decentralized execution]
            C --> G[Communication / graph / hybrid]
        """,
        "Taxonomy of actor-critic traffic signal control by algorithm family and coordination mechanism",
    )
    st.write(
        "The survey defines A2C as synchronous updates and A3C as asynchronous parallel agents "
        "sharing a global policy. PPO constrains policy updates; SAC adds entropy regularization; "
        "DDPG is deterministic continuous control; TD3 adds twin critics and delayed updates."
    )
    citation_line("mesbah2026", "sutton2018", "mnih2016", "schulman2017")

with section_card("Survey Table 1", "Condensed from Mesbah et al.; implementation status is added by this dashboard."):
    literature = pd.DataFrame(
        [
            {"Survey ref.": "[13]", "Algorithm": "A2C", "State": "IoT traffic flow, queue length", "Reward": "Delay, throughput", "Coordination": "Decentralized A2C", "Contribution": "Real-time adaptive control via IoT integration", "In this repo": "No IoT study"},
            {"Survey ref.": "[14]", "Algorithm": "A2C", "State": "Local + limited neighbor state", "Reward": "Queue length, flow stability", "Coordination": "Auto-learning communication links", "Contribution": "Queue reduction through decentralized communication", "In this repo": "No learned communication"},
            {"Survey ref.": "[15]", "Algorithm": "A2C", "State": "Local + navigation demand", "Reward": "Travel time, convergence", "Coordination": "Decentralized MARL + smart navigation", "Contribution": "Joint route guidance and signal co-adaptation", "In this repo": "No route adaptation"},
            {"Survey ref.": "[17]", "Algorithm": "A3C-style", "State": "Local + neighbor states", "Reward": "Delay, queue length", "Coordination": "Local critics + counterfactual reasoning", "Contribution": "Scalable coordination with reduced communication", "In this repo": "A3C is a stub"},
            {"Survey ref.": "[18]", "Algorithm": "PPO/SAC hybrid", "State": "Multi-view encoder + self-attention", "Reward": "Delay, queue length, entropy", "Coordination": "Transfer learning", "Contribution": "Robust, generalizable policies on Jinan data", "In this repo": "No transfer pipeline"},
            {"Survey ref.": "[19]", "Algorithm": "Asynchronous AC + LSTM", "State": "Temporal traffic states", "Reward": "Global delay, throughput", "Coordination": "Centralized vs independent vs cooperative", "Contribution": "Reward shaping fosters cooperation without communication", "In this repo": "No LSTM or shared reward study"},
            {"Survey ref.": "[20]", "Algorithm": "PPO", "State": "Network-scale spatiotemporal features", "Reward": "Delay, queue length", "Coordination": "Graph/attention-based", "Contribution": "Network-wide control with attention", "In this repo": "No graph policy"},
            {"Survey ref.": "[21]", "Algorithm": "DDPG", "State": "Local + shared features", "Reward": "Delay, queue length", "Coordination": "CTDE + communication", "Contribution": "Central critic, decentralized actors", "In this repo": "No DDPG agent"},
            {"Survey ref.": "[22]", "Algorithm": "DDPG", "State": "Coarse traffic images", "Reward": "Average travel time, delay", "Coordination": "Fully decentralized", "Contribution": "Visual state encoding in Monaco SUMO", "In this repo": "No visual state"},
            {"Survey ref.": "[23]", "Algorithm": "DDPG / MA2C", "State": "Multi-intersection AV states", "Reward": "Delay, throughput, flow efficiency", "Coordination": "MARL with smart routing", "Contribution": "Applied MA2C to autonomous-vehicle flow", "In this repo": "No AV routing"},
        ]
    )
    dataframe(literature, alt="Condensed literature comparison table with state, reward, coordination, contribution, and local implementation status")

info_note(
    "The survey excludes single-intersection and non-learning studies from its own corpus. This "
    "project intentionally starts with single-intersection sanity checks and matched classical "
    "baselines, so its evidence is complementary rather than a claim to reproduce the survey results."
)
