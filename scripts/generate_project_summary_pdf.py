#!/usr/bin/env python3
"""Generate a comprehensive project summary PDF for handoff to an AI explainer."""

from __future__ import annotations

from pathlib import Path
import datetime as dt

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, PageBreak, Table, TableStyle, KeepTogether, ListFlowable, ListItem, Preformatted
)

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "project_ai_summary.pdf"


def styles():
    ss = getSampleStyleSheet()
    ss.add(ParagraphStyle(name='DocTitle', parent=ss['Title'], fontSize=20, leading=24, alignment=TA_CENTER, spaceAfter=12, textColor=colors.HexColor('#123b5c')))
    ss.add(ParagraphStyle(name='Sub', parent=ss['Normal'], fontSize=10, leading=13, alignment=TA_CENTER, textColor=colors.HexColor('#444444'), spaceAfter=12))
    ss.add(ParagraphStyle(name='H', parent=ss['Heading2'], fontSize=13, leading=16, textColor=colors.HexColor('#123b5c'), spaceBefore=8, spaceAfter=6))
    ss.add(ParagraphStyle(name='H3', parent=ss['Heading3'], fontSize=10.5, leading=13, textColor=colors.HexColor('#123b5c'), spaceBefore=4, spaceAfter=3))
    ss.add(ParagraphStyle(name='BodyJ', parent=ss['Normal'], fontSize=9, leading=12, alignment=TA_JUSTIFY, spaceAfter=5))
    ss.add(ParagraphStyle(name='Small', parent=ss['Normal'], fontSize=8.5, leading=11, spaceAfter=4))
    ss.add(ParagraphStyle(name='CodeB', parent=ss['Code'], fontSize=7.6, leading=9.6, backColor=colors.HexColor('#f5f7fa'), borderPadding=3, spaceAfter=4))
    ss.add(ParagraphStyle(name='Cell', parent=ss['Normal'], fontSize=7.5, leading=9.5))
    ss.add(ParagraphStyle(name='CellH', parent=ss['Normal'], fontSize=7.5, leading=9.5, textColor=colors.white, fontName='Helvetica-Bold'))
    return ss


def tbl(headers, rows, col_widths, ss):
    data = [[Paragraph(h, ss['CellH']) for h in headers]] + [[Paragraph(str(c), ss['Cell']) for c in row] for row in rows]
    t = Table(data, colWidths=col_widths, repeatRows=1)
    t.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#2c5f7c')),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor('#f3f7fb')]),
        ('GRID', (0,0), (-1,-1), 0.35, colors.HexColor('#9bb3c7')),
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('PADDING', (0,0), (-1,-1), 3),
    ]))
    return t


def bullets(items, ss):
    return ListFlowable([ListItem(Paragraph(i, ss['Small']), leftIndent=8) for i in items], bulletType='bullet', leftIndent=6, bulletFontSize=6)


def build():
    ss = styles()
    story = []
    title = "Adaptive Traffic Signal Control with SUMO/TraCI"
    subtitle = "Comprehensive AI handoff summary: project goal, data flow, scenarios, metrics, and algorithm mathematics (classical + RL actor-critic)"
    story.append(Paragraph(title, ss['DocTitle']))
    story.append(Paragraph(subtitle, ss['Sub']))
    story.append(Paragraph(f"Generated: {dt.date.today().isoformat()} | Repository: a2c-tsc-thesis (Master PFE) | Simulation: SUMO 1.28.0 via TraCI | Python 3.12 | Dashboard: Streamlit", ss['Sub']))

    story.append(Paragraph("1. What this project is (for an AI explainer)", ss['H']))
    story.append(Paragraph(
        "This is a Master's thesis project that studies traffic signal control (TSC) using the microscopic traffic simulator SUMO (Simulation of Urban MObility) controlled through TraCI (Traffic Control Interface). "
        "The project implements and compares several signal-control algorithms under a matched evaluation protocol: a fixed-time baseline, Webster fixed-time planning, gap-out actuated control, and reinforcement learning (RL) actor-critic scaffolds (A2C, PPO, A3C-style, SAC). "
        "The system supports single-intersection and multi-intersection scenarios (including two connected/interconnected signalized intersections) and categorizes RL objectives as mono-objective (waiting only) or multi-objective (waiting + emissions/fuel). "
        "Results are saved as reproducible artifacts (steps.csv + summary.json with provenance hashes) and visualized in a Streamlit dashboard that can also launch the native SUMO-GUI.", ss['BodyJ']))

    story.append(Paragraph("2. Core problem and control decision", ss['H']))
    story.append(Paragraph(
        "Each signalized intersection has two conflicting green phases: NS_GREEN (north-south) and EW_GREEN (east-west). Between greens the controller must pass through safety phases: GREEN -> YELLOW -> ALL_RED -> next GREEN. "
        "At each simulation step (1 second) the controller observes queues/actuations on incoming lanes and decides whether to KEEP the current green or END it (switch to yellow, then all-red, then the other green). "
        "Safety constraints are enforced: minimum green, yellow duration, all-red duration, and maximum green (for actuated/RL).", ss['BodyJ']))
    story.append(tbl(
        ["Item", "Value (project default)", "Source in code/config"],
        [
            ["Simulation step", "1.0 s", "configs/*.yaml network.step_length_s; runner uses step_length_s"],
            ["Green phases", "NS_GREEN, EW_GREEN (2 actions)", "configs/* signal.phases / phase_groups; rl scripts"],
            ["Safety phases", "YELLOW 3s, ALL_RED 2s", "configs/* signal.phases; SUMO TLS program"],
            ["Min green / Max green", "min 7s, max 60s", "configs/* signal.safety / controller.gapout"],
            ["Legal transitions", "0->1->2->3->4->5->0", "configs/* signal.legal_transitions"],
            ["Observation boundary", "Incoming lanes only for queue/emissions; arrivals/departures network-wide", "src/evaluation/runner.py, metrics.py"],
        ], [3.2*cm, 5.0*cm, 8.3*cm], ss))

    story.append(Paragraph("3. Repository/data flow (how code is organized)", ss['H']))
    story.append(bullets([
        "<b>Network/scenario definition:</b> sumo/isolated, sumo/multi (2 independent), sumo/connected_corridor (2 interconnected), sumo/single_lane. XML (.nod/.edg/.tll/routes/sumocfg) compiled by netconvert build scripts.",
        "<b>Config contracts:</b> configs/*.yaml define lanes, TLS phases, safety bounds, and controller timing (single source of assumptions).",
        "<b>Runtime:</b> src/sumo_env.py resolves SUMO binaries from eclipse-sumo wheel (SUMO 1.28.0).",
        "<b>Control:</b> src/controllers/* (webster.py, gapout.py, a2c_agent.py, ppo_agent.py, sac_agent.py, rl_common.py) + src/env/tls.py.",
        "<b>Evaluation:</b> src/evaluation/runner.py runs TraCI loop and writes steps.csv/summary.json; src/evaluation/metrics.py owns metric math/units.",
        "<b>Entry points:</b> scripts/run_*.py (baseline/webster/gapout/a2c/ppo/a3c/sac + scenario runners + GUI).",
        "<b>Dashboard:</b> dashboard_web.py + app_pages/* + app_core/* (Streamlit multipage UI, detached native SUMO-GUI launch, comparison).",
    ], ss))

    story.append(Paragraph("4. Scenarios and multi-intersection support", ss['H']))
    story.append(tbl(
        ["Scenario", "Config / SUMO", "Intersections", "Purpose / note"],
        [
            ["Isolated", "configs/intersection.yaml; sumo/isolated/", "1 (center)", "Main matched single-intersection evaluation."],
            ["Two independent", "configs/two_intersections.yaml; sumo/multi/", "2 (j1_center, j2_center)", "Independent junctions, no connecting edge; used for actuated multi-junction baseline/gap-out."],
            ["Connected corridor", "configs/connected_corridor.yaml; sumo/connected_corridor/", "2 interconnected (j1_center, j2_center)", "Shared arterial links couple arrivals; static program has j2 offset (47s). Used as progression/scenario check; controllers can override offset when reinstalling program."],
            ["Single lane sanity", "configs/single_lane.yaml; sumo/single_lane/", "1 (center)", "Small wiring sanity check only; not matched performance evidence."],
        ], [2.7*cm, 5.4*cm, 2.2*cm, 6.2*cm], ss))
    story.append(Paragraph(
        "All algorithm runners support multi-junction configs (the RL/A3C/SAC scripts normalize single-junction config shape and iterate over tls_ids). "
        "The generic scripts/run_scenario.py can run baseline/gapout/a2c/ppo/a3c/sac on the connected corridor and other scenario configs.", ss['Small']))

    story.append(PageBreak())
    story.append(Paragraph("5. Metrics and mathematical definitions", ss['H']))
    story.append(Paragraph("Metrics are computed by src/evaluation/metrics.py from TraCI observations. Units follow SUMO/TraCI docs (emissions/fuel rates are mg/s, speed m/s).", ss['BodyJ']))
    story.append(tbl(
        ["Metric", "Formula / definition", "Unit", "Why used"],
        [
            ["Waiting increment (step)", "waiting_increment_s(t) = halted_count(t) * step_length_s; halted if speed <= 0.1 m/s on incoming lane", "s", "Queue delay proxy; avoids SUMO getWaitingTime reset issue."],
            ["Total waiting", "W = sum_t waiting_increment_s(t)", "s", "Primary congestion objective."],
            ["Mean waiting per arrival", "W / arrived_vehicles (0 if none)", "s/veh", "Normalizes by demand served."],
            ["Emission/fuel mass (step)", "mass_x(t) = rate_x(t) * step_length_s, where rate_x from TraCI lane.getCO2Emission/getFuelConsumption/getCO/getNOxEmission", "mg", "Converts mg/s rates to mass."],
            ["Total CO2/Fuel/CO/NOx", "M_x = sum_t mass_x(t)", "mg", "Environmental impact/cost."],
            ["Mean halting vehicles", "mean_t halted_count(t)", "veh", "Average queue size proxy."],
            ["Arrived/departed/unfinished", "arrived = unique vehicles seen; departed = arrived that left; unfinished = arrived-departed", "veh", "Throughput/completion."],
        ], [3.1*cm, 8.0*cm, 1.1*cm, 4.3*cm], ss))
    story.append(Paragraph("<b>Fair comparison rule:</b> compare only same scenario/config/seed/duration and matching provenance hashes. Do NOT rank controllers by raw RL reward. GUI runs are visualization demos (delay/shorter duration) and are excluded from matched evidence.", ss['Small']))

    story.append(Paragraph("6. Algorithms (how they work, with math)", ss['H']))

    story.append(Paragraph("6.1 Fixed-time baseline (classical)", ss['H3']))
    story.append(Paragraph("The fixed baseline uses the static SUMO TLS program from the network/config (e.g., NS green 42s, yellow 3s, all-red 2s, EW green 42s, yellow 3s, all-red 2s; cycle 94s). No adaptation. It is the reference for matched comparisons.", ss['BodyJ']))

    story.append(Paragraph("6.2 Webster fixed-time (classical, mono-objective planning)", ss['H3']))
    story.append(Paragraph("Webster computes a fixed cycle and green split from demand (critical lane-group flow ratios), then installs a static TLS program. Source: Webster, F.V. (1958), Traffic Signal Settings, Road Research Technical Paper 39.", ss['BodyJ']))
    story.append(Preformatted(
"""Inputs:
  q_i = demand/flow for critical movement i (veh/h)
  s_i = saturation flow for movement i (veh/h)
  y_i = q_i / s_i                    (flow ratio)
  Y   = sum(y_i)                     (must be < 1)
  L   = total lost time per cycle (s)

Webster optimum cycle:
  C0 = (1.5 * L + 5) / (1 - Y)

Effective green available:
  G_eff = C - L

Green split (proportional to flow ratio):
  g_i = (y_i / Y) * G_eff

Project implementation details (src/controllers/webster.py):
- If Y <= 0: fallback equal split / fallback cycle.
- If Y >= 1: saturated fallback (equal split, capped cycle) because denominator (1-Y) invalid.
- Cycle clipped to [min_cycle_s, max_cycle_s].
- Greens clipped to >= min_green_s and rebalanced to preserve total.""", ss['CodeB']))

    story.append(Paragraph("6.3 Gap-out actuated control (rule-based, mono-objective responsiveness)", ss['H3']))
    story.append(Paragraph(
        "Gap-out is an actuated controller (vehicle-actuated logic). It extends current green while vehicles keep arriving (actuations) but enforces min/max green. "
        "This project implements it in Python over TraCI (not SUMO's built-in actuator) so the logic is transparent and comparable. Reference concept: FHWA Traffic Signal Timing Manual (actuated/gap-out behavior).", ss['BodyJ']))
    story.append(Preformatted(
"""State (per TLS): current green phase, elapsed_green_s, extension_remaining_s
Parameters: min_green_s, max_green_s, unit_extension_s (gap), step_length_s

For each simulation step:
  actuation = vehicle crosses stop line on served incoming lane
             (lane changed from incoming lane to non-incoming lane)

  if elapsed_green_s < min_green_s:
      KEEP (min green protection)
  elif elapsed_green_s >= max_green_s:
      END (max-out)
  elif actuation_detected_on_served_approach:
      extension_remaining_s = unit_extension_s   (reset gap timer)
      KEEP
  else:
      extension_remaining_s -= step_length_s
      if extension_remaining_s <= 0:
          END (gap-out)
      else:
          KEEP

On END: set next phase to YELLOW -> ALL_RED -> next GREEN using legal transitions.""", ss['CodeB']))

    story.append(Paragraph("6.4 RL shared MDP (used by A2C/PPO/A3C/SAC scaffolds)", ss['H3']))
    story.append(Paragraph("The RL controllers use the same decision boundary as actuated control: decide KEEP or END current green only when in a green phase and min-green constraint is satisfied (max-green forces END). Implemented in scripts/run_a2c.py / run_ppo.py / run_a3c.py / run_sac.py with helpers in src/controllers/rl_common.py.", ss['BodyJ']))
    story.append(Preformatted(
"""Observation/state s_t (4 features, normalized):
  q_NS = halted vehicles on north+south incoming approaches
  q_EW = halted vehicles on east+west incoming approaches
  elapsed_green_s = time since current green started

  s_t = [
    min(q_NS / 20, 2),
    min(q_EW / 20, 2),
    clip((elapsed_green_s - min_green_s) / (max_green_s - min_green_s), 0, 1),
    extension_remaining_s / unit_extension_s
  ]

Action a_t (discrete):
  0 = KEEP current green
  1 = END current green (go to yellow/all-red/other green)

Safety/override:
  if elapsed_green_s < min_green_s: action forced KEEP
  if elapsed_green_s >= max_green_s: action forced END

Reward r_t (objective selectable):
  Mono-objective (waiting only):
    r_t = - W_step_t
  Multi-objective (waiting + emissions/fuel):
    r_t = - W_step_t - 0.000001 * CO2_rate_mg_s_t - 0.0000001 * fuel_rate_mg_s_t

Where W_step_t is waiting increment (s) over the step, and CO2/fuel are TraCI lane rates (mg/s).
Note: reward weights are small scaffold coefficients for scale balancing; comparisons should use measured metrics, not raw reward.""", ss['CodeB']))
    story.append(Paragraph("<b>No-model behavior:</b> if no trained .pt model is loaded, RL scripts fall back to gap-out heuristic (extension expired => END) so the pipeline remains runnable. These runs are labeled demo/heuristic.", ss['Small']))

    story.append(Paragraph("6.5 A2C (Advantage Actor-Critic, synchronous) - RL", ss['H3']))
    story.append(Paragraph("A2C uses an actor (policy) and critic (value baseline) updated synchronously. References: Sutton & Barto (2018) for actor-critic/advantage; Mnih et al. (2016) A3C paper introduces advantage actor-critic/asynchronous context; survey context Mesbah et al. (2025/2026).", ss['BodyJ']))
    story.append(Preformatted(
"""Networks (src/controllers/a2c_agent.py):
  Actor  pi_theta(a|s) = softmax(MLP(s)) over {KEEP,END}
  Critic V_phi(s)      = MLP(s) scalar

Rollout (episode): store (s_t, a_t, r_t, log pi(a_t|s_t), V(s_t), done_t)

Return (Monte Carlo):
  G_t = r_t + gamma * G_{t+1} * (1-done_t),   gamma=0.99

Advantage:
  A_t = G_t - V_phi(s_t)

Losses:
  L_actor  = - E[ log pi_theta(a_t|s_t) * stop_gradient(A_t) ]
  L_critic = E[ (A_t)^2 ]
  L_total  = L_actor + 0.5 * L_critic

Optimization: Adam(lr=3e-4). (Small MLP, synchronous single-environment scaffold.)""", ss['CodeB']))

    story.append(Paragraph("6.6 PPO (Proximal Policy Optimization, clipped) - RL", ss['H3']))
    story.append(Paragraph("PPO is actor-critic with a clipped surrogate objective to limit policy update size. Reference: Schulman et al. (2017), Proximal Policy Optimization Algorithms, arXiv:1707.06347.", ss['BodyJ']))
    story.append(Preformatted(
"""Collect rollout with old policy pi_old:
  store states s_t, actions a_t, old log-prob logp_old_t, rewards r_t, values V_t, dones

Compute returns and advantages:
  G_t = r_t + gamma * G_{t+1} * (1-done_t)
  A_t = G_t - V_t
  normalize A_t (mean/std) for stability

Probability ratio:
  ratio_t = exp(log pi_theta(a_t|s_t) - logp_old_t)

Clipped surrogate objective:
  L_clip = E[min(ratio_t * A_t, clip(ratio_t, 1-eps, 1+eps) * A_t)]

Critic loss:
  L_value = E[(G_t - V_phi(s_t))^2]

Entropy bonus:
  H = E[-sum_a pi_theta(a|s) log pi_theta(a|s)]

Total (minimized):
  L = -L_clip + 0.5 * L_value - 0.01 * H

Default scaffold params: gamma=0.99, lr=3e-4, eps=0.2, epochs=4.""", ss['CodeB']))

    story.append(Paragraph("6.7 A3C-style (Asynchronous Advantage Actor-Critic) scaffold - RL", ss['H3']))
    story.append(Paragraph(
        "A3C (Mnih et al., 2016, PMLR 48) uses multiple asynchronous workers that interact with separate environment copies and apply gradients to a shared global network. "
        "In this repository, a minimal A3C-style scaffold is provided (shared actor-critic update across worker episodes). "
        "For robustness on local Windows/SUMO, the default local mode runs worker updates sequentially in isolated SUMO processes (not a claim of true parallel asynchronous speedup).", ss['BodyJ']))
    story.append(Preformatted(
"""Conceptual A3C:
  global parameters: theta (actor), phi (critic)
  for each worker (async):
    sync local <- global
    run episode / n-step rollout
    compute advantage A_t and gradients
    apply gradients to global theta,phi asynchronously

Project local scaffold:
  - same A2C network/loss and same MDP reward options (mono/multi)
  - worker episodes update a shared model across iterations
  - sequential robust mode for local SUMO/Windows reliability
  - artifact/script: scripts/run_a3c.py, model names a3c_{objective}_model.pt""", ss['CodeB']))

    story.append(Paragraph("6.8 SAC (Soft Actor-Critic, discrete scaffold) - RL", ss['H3']))
    story.append(Paragraph("SAC maximizes expected return plus entropy (encouraging exploration/stochasticity). Reference: Haarnoja et al. (2018), Soft Actor-Critic, ICML/PMLR 80 (arXiv:1801.01290). This project includes a small synchronous discrete SAC scaffold for keep/end-green.", ss['BodyJ']))
    story.append(Preformatted(
"""Discrete SAC components (src/controllers/sac_agent.py):
  Actor: pi_theta(a|s) = softmax(logits_theta(s))
  Twin critics: Q_w1(s,a), Q_w2(s,a) (mitigate overestimation)
  Target critics: Q_w1^-, Q_w2^-
  Replay buffer D stores (s,a,r,s',done)

Soft target:
  V(s') = sum_a pi(a|s') * (min(Q_w1^-(s',a), Q_w2^-(s',a)) - alpha * log pi(a|s'))
  y = r + gamma * (1-done) * V(s')

Critic loss:
  L_Q = E[(Q_w1(s,a)-y)^2 + (Q_w2(s,a)-y)^2]

Actor loss:
  L_pi = E_s[ sum_a pi(a|s) * (alpha * log pi(a|s) - min(Q_w1(s,a), Q_w2(s,a))) ]

Target update (soft):
  w^- <- tau*w + (1-tau)*w^-

Defaults: gamma=0.99, tau=0.005, alpha=0.2, lr=3e-4, replay=20000, batch=64.""", ss['CodeB']))

    story.append(PageBreak())
    story.append(Paragraph("7. Mono-objective vs multi-objective categorization", ss['H']))
    story.append(tbl(
        ["Category", "Algorithms", "Objective / signal logic"],
        [
            ["Classical mono-objective (delay/capacity proxy)", "Fixed baseline, Webster", "Fixed timing plans. Webster minimizes delay proxy via cycle/green split from flow ratios (not learned)."],
            ["Rule-based actuated (queue/actuation responsiveness)", "Gap-out", "Ends green on gap-out/max-out with min-green safety; reacts to vehicle actuations (proxy for queue service)."],
            ["RL mono-objective", "A2C/PPO/A3C/SAC (objective=mono)", "Reward = -waiting_increment_s. Learns keep/end-green policy to reduce delay."],
            ["RL multi-objective", "A2C/PPO/A3C/SAC (objective=multi)", "Reward = -waiting_increment_s - 0.000001*CO2_rate - 0.0000001*fuel_rate. Balances delay and emissions/fuel."],
            ["Planned multi-objective extension", "QCF-ESW", "Queue-focused critic + entropy-based adaptive weights (planned; not implemented in repo)."],
        ], [3.2*cm, 3.5*cm, 9.8*cm], ss))

    story.append(Paragraph("8. How to run (practical commands)", ss['H']))
    story.append(Preformatted(
"""# Setup
pip install -r requirements-dev.txt
python scripts/check_sumo.py

# Run dashboard
streamlit run dashboard_web.py

# Classical / actuated
python scripts/run_baseline.py --seed 1
python scripts/run_webster.py --seed 1
python scripts/run_gapout.py --seed 1

# RL (isolated or multi-intersection config)
python scripts/run_a2c.py --config configs/intersection.yaml --objective multi --seed 1
python scripts/run_ppo.py --config configs/two_intersections.yaml --objective mono --seed 1
python scripts/run_sac.py --config configs/connected_corridor.yaml --objective multi --seed 1
python scripts/run_a3c.py --config configs/connected_corridor.yaml --objective multi --train --workers 2 --episodes 2

# Any controller on interconnected corridor scenario
python scripts/run_scenario.py --config configs/connected_corridor.yaml --controller a2c --objective multi --seed 1
python scripts/run_scenario_gui.py --config configs/connected_corridor.yaml --controller gapout --seed 1 --steps 300 --delay-ms 50
""", ss['CodeB']))

    story.append(Paragraph("9. Evidence/artifacts and current status (important for honesty)", ss['H']))
    story.append(bullets([
        "Each run writes results/*/steps.csv and summary.json. Runner summaries include provenance (seed, SUMO version, config hash).",
        "Matched clean evidence requires same scenario/config, same seed/protocol, and hash-consistent inputs. GUI runs are demos only.",
        "RL scaffolds are runnable. If no trained model is loaded, they use gap-out heuristic fallback and must be labeled heuristic/demo.",
        "A3C is a minimal local scaffold (sequential worker updates for robustness), not a full asynchronous multi-process reproduction.",
        "SAC is a small discrete synchronous scaffold, not a published SAC-TSC benchmark reproduction.",
        "QCF-ESW is planned only (no implementation artifact).",
    ], ss))

    story.append(Paragraph("10. References (real sources used by project)", ss['H']))
    story.append(bullets([
        "Webster, F.V. (1958). Traffic Signal Settings. Road Research Technical Paper No. 39, HMSO.",
        "SUMO Documentation / TraCI Documentation. Eclipse SUMO (simulation and TraCI control interface).",
        "FHWA (2008). Traffic Signal Timing Manual (actuated control / gap-out concepts).",
        "Sutton, R.S., Barto, A.G. (2018). Reinforcement Learning: An Introduction (2nd ed.). MIT Press.",
        "Mnih, V. et al. (2016). Asynchronous Methods for Deep Reinforcement Learning. ICML/PMLR 48.",
        "Schulman, J., Wolski, F., Dhariwal, P., Radford, A., Klimov, O. (2017). Proximal Policy Optimization Algorithms. arXiv:1707.06347.",
        "Haarnoja, T. et al. (2018). Soft Actor-Critic: Off-Policy Maximum Entropy Deep Reinforcement Learning with a Stochastic Actor. ICML/PMLR 80 (arXiv:1801.01290).",
        "Mesbah, M. et al. (2025/2026 chapter). Actor-Critic Methods for Multi-agent Traffic Signal Control: A Decade of Progress (2015-2025). (Survey; DOI 10.1007/978-3-032-28094-7_44).",
    ], ss))
    story.append(Paragraph("<i>Note for AI explainer:</i> Use this document as the source of truth for what is implemented in this repository. Distinguish implemented scaffolds from literature definitions and do not invent experimental results.", ss['Small']))

    doc = SimpleDocTemplate(str(OUT), pagesize=A4, leftMargin=1.4*cm, rightMargin=1.4*cm, topMargin=1.3*cm, bottomMargin=1.3*cm)
    doc.build(story)
    print(OUT)


if __name__ == '__main__':
    build()
