"""Real bibliographic anchors used by the dashboard.

Nothing in this module is inferred from code: each entry is a paper, standard,
or official documentation page that supports a claim shown in the app. GitHub
repositories are deliberately excluded.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Citation:
    key: str
    authors: str
    year: str
    title: str
    venue: str
    url: str
    supports: str


CITATIONS: tuple[Citation, ...] = (
    Citation(
        key="webster1958",
        authors="F. V. Webster",
        year="1958",
        title="Traffic Signal Settings",
        venue="Road Research Technical Paper 39, Her Majesty's Stationery Office",
        url="https://www.sinaldetransito.com.br/artigos/traffic_signals_webster.pdf",
        supports="Fixed-time cycle-length and green-split formulas used by the Webster controller.",
    ),
    Citation(
        key="sumo",
        authors="Eclipse SUMO Team",
        year="1.28.0",
        title="Eclipse SUMO Documentation",
        venue="DLR Institute for Transportation Systems Engineering",
        url="https://sumo.dlr.de/docs/",
        supports="Network files, SUMO configuration, sumo-gui, TraCI, and emission-unit semantics.",
    ),
    Citation(
        key="traci",
        authors="Eclipse SUMO Team",
        year="1.28.0",
        title="TraCI documentation",
        venue="Eclipse SUMO",
        url="https://sumo.dlr.de/docs/TraCI.html",
        supports="TraCI control loop and the interface used to read vehicles and set signal programs.",
    ),
    Citation(
        key="mesbah2026",
        authors="M. Mesbah et al.",
        year="2026",
        title="Actor-Critic Methods for Multi-agent Traffic Signal Control: A Decade of Progress (2015-2025)",
        venue="Springer book chapter, DOI 10.1007/978-3-032-28094-7_44",
        url="https://doi.org/10.1007/978-3-032-28094-7_44",
        supports="Survey taxonomy, actor-critic distinction, multi-agent scalability, and fairness caveats.",
    ),
    Citation(
        key="sutton2018",
        authors="R. S. Sutton and A. G. Barto",
        year="2018",
        title="Reinforcement Learning: An Introduction (2nd ed.)",
        venue="MIT Press",
        url="https://incompleteideas.net/book/the-book-2nd.html",
        supports="Actor-critic, advantage, policy gradient, and value-function definitions.",
    ),
    Citation(
        key="mnih2016",
        authors="V. Mnih et al.",
        year="2016",
        title="Asynchronous Methods for Deep Reinforcement Learning",
        venue="Proceedings of the 33rd International Conference on Machine Learning, PMLR 48",
        url="https://proceedings.mlr.press/v48/mniha16.html",
        supports="A3C definition: asynchronous parallel workers updating a shared model; not implemented here.",
    ),
    Citation(
        key="schulman2017",
        authors="J. Schulman et al.",
        year="2017",
        title="Proximal Policy Optimization Algorithms",
        venue="arXiv:1707.06347",
        url="https://arxiv.org/abs/1707.06347",
        supports="PPO clipped surrogate objective and the distinction from plain actor-critic updates.",
    ),
    Citation(
        key="haarnoja2018",
        authors="T. Haarnoja et al.",
        year="2018",
        title="Soft Actor-Critic: Off-Policy Maximum Entropy Deep Reinforcement Learning with a Stochastic Actor",
        venue="Proceedings of the 35th International Conference on Machine Learning, PMLR 80",
        url="https://arxiv.org/abs/1801.01290",
        supports="SAC definition (maximum-entropy actor-critic); local implementation is a small synchronous discrete scaffold.",
    ),
    Citation(
        key="fhwa2008",
        authors="Federal Highway Administration",
        year="2008",
        title="Traffic Signal Timing Manual, Chapter 5: Operational Strategies",
        venue="FHWA-HOP-08-024",
        url="https://ops.fhwa.dot.gov/publications/fhwahop08024/chapter5.htm",
        supports="Peak-period terminology and the practical role of fixed and actuated signal plans.",
    ),
)

CITATION_BY_KEY = {citation.key: citation for citation in CITATIONS}


@dataclass(frozen=True)
class SourceMapRow:
    component: str
    dashboard_change: str
    project_source: str
    external_source: str
    claim: str


SOURCE_MAP: tuple[SourceMapRow, ...] = (
    SourceMapRow(
        component="Entrypoint / navigation",
        dashboard_change="dashboard_web.py rewritten as st.navigation multipage router with grouped sidebar pages.",
        project_source="dashboard_web.py, app_pages/",
        external_source="Streamlit multipage-apps reference",
        claim="Pages are explicitly routed; app_pages/ avoids legacy pages/ auto-discovery conflicts.",
    ),
    SourceMapRow(
        component="Theme",
        dashboard_change="Theme tokens moved to .streamlit/config.toml; no custom CSS injected.",
        project_source=".streamlit/config.toml",
        external_source="Streamlit theme reference",
        claim="Colors, radii, fonts, padding, chart and dataframe palettes are config-owned.",
    ),
    SourceMapRow(
        component="KPI cards",
        dashboard_change="Bordered metric cards, badges, captions, and accessible chart alt text.",
        project_source="app_core/ui.py, app_pages/home.py",
        external_source="Streamlit dashboards and charts references",
        claim="Dashboard layout uses supported border/card APIs and ECharts for dashboard charts.",
    ),
    SourceMapRow(
        component="Clean comparison",
        dashboard_change="Matched 900 s seed-1 runs are separated from GUI demos and heuristic demos.",
        project_source="src/evaluation/runner.py, results/evaluation/**/summary.json",
        external_source="SUMO documentation; FHWA signal timing manual",
        claim="Hash provenance, seed, duration, and controller status decide comparability.",
    ),
    SourceMapRow(
        component="Webster controls",
        dashboard_change="Formula inputs, flow overrides, cycle bounds, and fallback notes exposed before running.",
        project_source="src/controllers/webster.py, notes/algorithms/webster.md, scripts/run_webster.py",
        external_source="webster1958",
        claim="C0=(1.5L+5)/(1-Y) and g_i=(y_i/Y)(C-L), with clipping and fallbacks handled by the project code.",
    ),
    SourceMapRow(
        component="Gap-out controls",
        dashboard_change="Minimum green, unit extension, maximum green, and per-junction controller statistics shown.",
        project_source="src/controllers/gapout.py, notes/algorithms/gapout.md, scripts/run_gapout.py",
        external_source="fhwa2008; traci",
        claim="Gap-out, max-out, and extension logic is an actuated control loop implemented over TraCI.",
    ),
    SourceMapRow(
        component="A2C / PPO / A3C",
        dashboard_change="Learned paths, heuristic fallbacks, reward definitions, and A3C stub status are separated.",
        project_source="scripts/run_a2c.py, scripts/run_ppo.py, scripts/run_a3c.py, src/controllers/*_agent.py",
        external_source="sutton2018; mnih2016; schulman2017; mesbah2026",
        claim="A2C, PPO, and A3C are distinct algorithms; only the synchronous A2C/PPO scaffolds exist here.",
    ),
    SourceMapRow(
        component="Metric pruning",
        dashboard_change="Kept/dropped metrics and the ALL-row caveat are documented and shown in the UI.",
        project_source="src/evaluation/metrics.py, notes/algorithms/metrics.md, notes/experiments/output-schema.md",
        external_source="sumo; traci",
        claim="TraCI rate units and the observation boundary determine which metrics can be compared.",
    ),
    SourceMapRow(
        component="Scenarios",
        dashboard_change="Single-lane sanity check and connected corridor are isolated under sumo/ and configs/.",
        project_source="sumo/single_lane/, sumo/connected_corridor/, scripts/run_scenario.py",
        external_source="sumo",
        claim="Scenario artifacts are written to results/scenarios/ and never used as matched core evidence.",
    ),
    SourceMapRow(
        component="Literature taxonomy",
        dashboard_change="Survey taxonomy and implementation status appear together, with real citations only.",
        project_source="references/ARTICLE_REFERENCE.pdf, notes/literature-taxonomy.md",
        external_source="mesbah2026",
        claim="Surveyed methods are not presented as implemented unless repository code proves it.",
    ),
)


def markdown_link(key: str, label: str | None = None) -> str:
    """Return a Markdown citation link for a known key."""
    citation = CITATION_BY_KEY[key]
    text = label or f"{citation.authors} ({citation.year})"
    return f"[{text}]({citation.url})"

def citation_table(keys: list[str] | None = None):
    """Return a DataFrame of citations for the References page."""
    import pandas as pd
    items = [CITATION_BY_KEY[k] for k in keys] if keys else list(CITATIONS)
    return pd.DataFrame([
        {"Key": c.key, "Authors": c.authors, "Year": c.year, "Title": c.title, "Venue": c.venue, "URL": c.url, "Supports": c.supports}
        for c in items
    ])



def footnote_bundle(*keys: str) -> str:
    """Return a compact Markdown line of cited sources."""
    return " · ".join(markdown_link(key) for key in keys)
