"""Metric-pruning rationale and measured units."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from app_core.ui import citation_line, dataframe, diagram, info_note, page_header, section_card

page_header(
    "Metric choice",
    "Overlapping quantities are grouped, one focused set is kept, and dropped quantities are named with the reason.",
    "balance",
    (("Units verified", "green"), ("One seed", "orange")),
)

with section_card("Kept metrics", "One congestion measure, one demand-normalized companion, two environmental masses, one queue proxy, and throughput."):
    kept = pd.DataFrame(
        [
            {"Metric": "waiting_total_s", "Unit": "s", "Role": "Primary congestion measure", "Why kept": "Direct accumulated halted waiting on incoming lanes.", "Source": "src/evaluation/metrics.py"},
            {"Metric": "mean_waiting_s_per_arrival", "Unit": "s/veh", "Role": "Demand-normalized companion", "Why kept": "Prevents a lower total caused by fewer arrivals from looking like an improvement.", "Source": "src/evaluation/metrics.py"},
            {"Metric": "co2_total_mg", "Unit": "mg", "Role": "Environmental primary", "Why kept": "Integrated from lane CO2 emission rate; reported in kg in comparison charts.", "Source": "SUMO TraCI lane.getCO2Emission"},
            {"Metric": "fuel_total_mg", "Unit": "mg", "Role": "Environmental support", "Why kept": "Same integration path as CO2; kept as a cross-check, not a separate headline.", "Source": "SUMO TraCI lane.getFuelConsumption"},
            {"Metric": "mean_halting_vehicles", "Unit": "veh", "Role": "Queue proxy", "Why kept": "Shows stop-and-go state without claiming a true queue-length measurement.", "Source": "speed <= 0.1 m/s threshold"},
            {"Metric": "arrived / departed / unfinished", "Unit": "veh", "Role": "Throughput context", "Why kept": "Needed to interpret waiting per arrival and unfinished trips at episode end.", "Source": "whole-network vehicle IDs"},
        ]
    )
    dataframe(kept, alt="Kept metrics with units, roles, reasons, and sources")

with section_card("Dropped or demoted metrics", "These are still visible in raw artifacts where useful, but are not used to rank controllers."):
    dropped = pd.DataFrame(
        [
            {"Metric / group": "agent reward", "Decision": "Dropped from comparison", "Reason": "Training objective is internal to A2C/PPO demos and its scale is not comparable across controllers."},
            {"Metric / group": "vehicle.getWaitingTime", "Decision": "Not used", "Reason": "SUMO resets it when a vehicle moves; the increment is not the waiting gained in a step."},
            {"Metric / group": "mean speed / travel time", "Decision": "Not recorded", "Reason": "No artifact exports these; adding them would require changing the evaluation boundary."},
            {"Metric / group": "CO and NOx", "Decision": "Supporting only", "Reason": "Highly correlated with the CO2/fuel group; retained in artifacts but omitted from headline charts."},
            {"Metric / group": "per-step emission rates", "Decision": "Demoted", "Reason": "Rates are mg/s; steps.csv stores integrated per-step masses after multiplying by step length."},
            {"Metric / group": "GUI wall-clock time", "Decision": "Dropped", "Reason": "Visualisation delay is a demonstration setting, not controller performance."},
        ]
    )
    dataframe(dropped, alt="Dropped or demoted metrics with the reason for each decision")

diagram(
    """
    flowchart LR
        A[All TraCI observations] --> B[Remove non-comparable values]
        B --> C[Group overlapping measures]
        C --> D[Congestion: waiting total + per arrival]
        C --> E[Environment: CO2 + fuel]
        C --> F[Queue proxy: halted vehicles]
        C --> G[Context: arrivals and departures]
        D --> H[Focused comparison set]
        E --> H
        F --> H
        G --> H
    """,
    "Metric pruning flow from all TraCI observations to a focused comparison set of waiting, emissions, queue proxy, and throughput context",
)

info_note(
    "Peak-period labels are scenario descriptors, not a universal definition: FHWA uses operational "
    "period concepts for signal timing, while this project's matched run is a fixed 900 s demand "
    "window. Do not call it a peak period without stating the demand profile."
)
citation_line("sumo", "traci", "fhwa2008")
