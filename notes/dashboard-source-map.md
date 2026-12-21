# Dashboard source map

`dashboard_web.py` is a router only. Shared helpers live in `app_core/`, and each page in `app_pages/` owns its content. The **Sources & change map** page (`app_pages/sources.py`) renders `app_core/citations.py::SOURCE_MAP` live; this note is the written mirror of that table. GitHub repositories are not used as evidence.

## Allowed bibliography

Only these eight external sources are cited in the dashboard. Streamlit reference labels below are copied verbatim from `SOURCE_MAP`; they are not given extra links or used as bibliography claims.

| Key | Source | Link | Supports |
| --- | --- | --- | --- |
| `webster1958` | F. V. Webster (1958), *Traffic Signal Settings*, Road Research Technical Paper 39 | [PDF](https://www.sinaldetransito.com.br/artigos/traffic_signals_webster.pdf) | Fixed-time cycle and green-split formulas |
| `sumo` | Eclipse SUMO Team (1.28.0), *Eclipse SUMO Documentation* | [Docs](https://sumo.dlr.de/docs/) | Network files, sumocfg, sumo-gui, TraCI, emission units |
| `traci` | Eclipse SUMO Team (1.28.0), *TraCI documentation* | [TraCI](https://sumo.dlr.de/docs/TraCI.html) | TraCI control loop, vehicle reads and signal writes |
| `mesbah2026` | M. Mesbah et al. (2026), *Actor-Critic Methods for Multi-agent Traffic Signal Control: A Decade of Progress (2015-2025)* | [DOI 10.1007/978-3-032-28094-7_44](https://doi.org/10.1007/978-3-032-28094-7_44) | Survey taxonomy, actor-critic distinction, scalability and fairness caveats |
| `sutton2018` | R. S. Sutton and A. G. Barto (2018), *Reinforcement Learning: An Introduction*, 2nd ed. | [Book](https://incompleteideas.net/book/the-book-2nd.html) | Actor-critic, advantage, policy gradient, value functions |
| `mnih2016` | V. Mnih et al. (2016), *Asynchronous Methods for Deep Reinforcement Learning*, PMLR 48 | [PMLR](https://proceedings.mlr.press/v48/mniha16.html) | A3C definition; not implemented here |
| `schulman2017` | J. Schulman et al. (2017), *Proximal Policy Optimization Algorithms*, arXiv:1707.06347 | [arXiv](https://arxiv.org/abs/1707.06347) | PPO clipped surrogate objective |
| `fhwa2008` | FHWA (2008), *Traffic Signal Timing Manual*, chapter 5 | [Chapter 5](https://ops.fhwa.dot.gov/publications/fhwahop08024/chapter5.htm) | Fixed and actuated plan terminology |

## Dashboard change → source

| Component | Dashboard change | Project source | External source | Claim |
| --- | --- | --- | --- | --- |
| Entrypoint / navigation | `dashboard_web.py` rewritten as `st.navigation` multipage router with grouped sidebar pages. | `dashboard_web.py`, `app_pages/` | Streamlit multipage-apps reference | Pages are explicitly routed; `app_pages/` avoids legacy `pages/` auto-discovery conflicts. |
| Theme | Theme tokens moved to `.streamlit/config.toml`; no custom CSS injected. | `.streamlit/config.toml` | Streamlit theme reference | Colors, radii, fonts, padding, chart and dataframe palettes are config-owned. |
| KPI cards | Bordered metric cards, badges, captions, and accessible chart alt text. | `app_core/ui.py`, `app_pages/home.py` | Streamlit dashboards and charts references | Dashboard layout uses supported border/card APIs and ECharts for dashboard charts. |
| Clean comparison | Matched 900 s seed-1 runs are separated from GUI demos and heuristic demos. | `src/evaluation/runner.py`, `results/evaluation/**/summary.json` | [SUMO docs](https://sumo.dlr.de/docs/); [FHWA chapter 5](https://ops.fhwa.dot.gov/publications/fhwahop08024/chapter5.htm) | Hash provenance, seed, duration, and controller status decide comparability. |
| Webster controls | Formula inputs, flow overrides, cycle bounds, and fallback notes exposed before running. | `src/controllers/webster.py`, `notes/algorithms/webster.md`, `scripts/run_webster.py` | [webster1958](https://www.sinaldetransito.com.br/artigos/traffic_signals_webster.pdf) | `C0=(1.5L+5)/(1-Y)` and `g_i=(y_i/Y)(C-L)`, with clipping and fallbacks handled by the project code. |
| Gap-out controls | Minimum green, unit extension, maximum green, and per-junction controller statistics shown. | `src/controllers/gapout.py`, `notes/algorithms/gapout.md`, `scripts/run_gapout.py` | [FHWA chapter 5](https://ops.fhwa.dot.gov/publications/fhwahop08024/chapter5.htm); [TraCI](https://sumo.dlr.de/docs/TraCI.html) | Gap-out, max-out, and extension logic is an actuated control loop implemented over TraCI. |
| A2C / PPO / A3C | Learned paths, heuristic fallbacks, reward definitions, and A3C stub status are separated. | `scripts/run_a2c.py`, `scripts/run_ppo.py`, `scripts/run_a3c.py`, `src/controllers/a2c_agent.py`, `src/controllers/ppo_agent.py` | [Sutton & Barto](https://incompleteideas.net/book/the-book-2nd.html); [Mnih et al.](https://proceedings.mlr.press/v48/mniha16.html); [Schulman et al.](https://arxiv.org/abs/1707.06347); [Mesbah et al.](https://doi.org/10.1007/978-3-032-28094-7_44) | A2C, PPO, and A3C are distinct algorithms; only the synchronous A2C/PPO scaffolds exist here. |
| Metric pruning | Kept/dropped metrics and the `ALL`-row caveat are documented and shown in the UI. | `src/evaluation/metrics.py`, `notes/algorithms/metrics.md`, `notes/experiments/output-schema.md`, `app_pages/metrics.py` | [SUMO docs](https://sumo.dlr.de/docs/); [TraCI](https://sumo.dlr.de/docs/TraCI.html) | TraCI rate units and the observation boundary determine which metrics can be compared. |
| Scenarios | Single-lane sanity check and connected corridor are isolated under `sumo/` and `configs/`. | `sumo/single_lane/`, `sumo/connected_corridor/`, `scripts/run_scenario.py`, `app_pages/scenarios.py`, `results/scenarios/` | [SUMO docs](https://sumo.dlr.de/docs/) | Scenario artifacts are written to `results/scenarios/` and never used as matched core evidence. |
| Literature taxonomy | Survey taxonomy and implementation status appear together, with real citations only. | `references/ARTICLE_REFERENCE.pdf`, `notes/literature-taxonomy.md`, `app_pages/literature.py` | [Mesbah et al.](https://doi.org/10.1007/978-3-032-28094-7_44) | Surveyed methods are not presented as implemented unless repository code proves it. |

## Runtime and test anchors

| Anchor | Value / location |
| --- | --- |
| Streamlit pin | `requirements-dev.txt`: `streamlit==1.68.0` |
| Theme owner | `.streamlit/config.toml` |
| Dashboard helper tests | `tests/test_app_core.py` |
| Runtime versions | SUMO 1.28.0, Python 3.12.7, Streamlit 1.68.0 |
| Matched two-junction baseline | `results/evaluation/baseline/two-intersections/seed-1` |
| Scenario artifacts | `results/scenarios/single_lane/`, `results/scenarios/connected_corridor/` |

The scenario row is rendered by `app_pages/scenarios.py`; its artifacts are wiring/progression checks, not evidence that a controller performs better.
