#!/usr/bin/env python3
"""Simple dashboard to run and compare all implemented controllers.

Usage:
    python scripts/dashboard.py

This is a menu-driven launcher for the project's experiment scripts. It
avoids extra dependencies (no Streamlit/Flask) so it works in any terminal.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = sys.executable or "python"


def run_cmd(args: list[str]) -> int:
    print("\n> " + " ".join(args) + "\n", flush=True)
    result = subprocess.run(args, cwd=ROOT)
    return result.returncode


def menu() -> None:
    while True:
        print("\n=== TSC Thesis Dashboard ===")
        print("1) Run baseline (single intersection, headless)")
        print("2) Run Webster (single intersection, headless)")
        print("3) Run Webster GUI (single intersection, watch)")
        print("4) Run Gap-out (two intersections, headless)")
        print("5) Run Gap-out GUI (two intersections, watch)")
        print("6) Run A2C demo (single intersection, headless)")
        print("7) Run A2C demo GUI (single intersection, watch)")
        print("8) Run ALL quick comparison (baseline + Webster + Gap-out, seed 1)")
        print("9) Build networks (isolated + multi)")
        print("0) Exit")
        choice = input("\nSelect: ").strip()

        if choice == "0":
            break
        if choice == "1":
            run_cmd([PY, "scripts/run_baseline.py", "--seed", "1"])
        elif choice == "2":
            run_cmd([PY, "scripts/run_webster.py", "--seed", "1"])
        elif choice == "3":
            steps = input("Steps [300]: ").strip() or "300"
            delay = input("Delay ms [50]: ").strip() or "50"
            run_cmd([PY, "scripts/run_webster_gui.py", "--steps", steps, "--delay-ms", delay])
        elif choice == "4":
            run_cmd([PY, "scripts/run_gapout.py", "--seed", "1"])
        elif choice == "5":
            steps = input("Steps [300]: ").strip() or "300"
            delay = input("Delay ms [50]: ").strip() or "50"
            run_cmd([PY, "scripts/run_gapout_gui.py", "--steps", steps, "--delay-ms", delay])
        elif choice == "6":
            run_cmd([PY, "scripts/run_a2c.py", "--seed", "1"])
        elif choice == "7":
            steps = input("Steps [300]: ").strip() or "300"
            delay = input("Delay ms [50]: ").strip() or "50"
            run_cmd([PY, "scripts/run_a2c_gui.py", "--steps", steps, "--delay-ms", delay])
        elif choice == "8":
            print("\n--- Running baseline ---")
            run_cmd([PY, "scripts/run_baseline.py", "--seed", "1"])
            print("\n--- Running Webster ---")
            run_cmd([PY, "scripts/run_webster.py", "--seed", "1"])
            print("\n--- Running Gap-out (two intersections) ---")
            run_cmd([PY, "scripts/run_gapout.py", "--seed", "1"])
            print("\nDone. Compare results under results/ and results/evaluation/.")
        elif choice == "9":
            run_cmd([PY, "sumo/isolated/build_network.py"])
            run_cmd([PY, "sumo/multi/build_network.py"])
        else:
            print("Invalid choice.")


if __name__ == "__main__":
    try:
        menu()
    except KeyboardInterrupt:
        print("\nExiting.")
        raise SystemExit(0)
