#!/usr/bin/env python3
"""Report the SUMO and Python environment used by this project."""

from __future__ import annotations

import importlib.metadata
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.sumo_env import add_tools_to_path, binary_version  # noqa: E402

BINARIES = ("sumo", "sumo-gui", "netconvert", "duarouter")
FILES = (
    "sumo/isolated/intersection.net.xml",
    "sumo/isolated/routes.rou.xml",
    "sumo/isolated/intersection.sumocfg",
    "configs/intersection.yaml",
)


def package_version() -> str | None:
    try:
        return importlib.metadata.version("eclipse-sumo")
    except importlib.metadata.PackageNotFoundError:
        return None


def main() -> int:
    report: dict[str, object] = {
        "python": sys.version.split()[0],
        "sumo_package": package_version(),
        "sumo_home": None,
        "binaries": {},
        "python_modules": {},
        "files": {},
    }
    failures: list[str] = []

    try:
        home = add_tools_to_path()
        report["sumo_home"] = str(home)
    except RuntimeError as exc:
        failures.append(str(exc))

    binaries = report["binaries"]
    assert isinstance(binaries, dict)
    for name in BINARIES:
        try:
            binaries[name] = binary_version(name)
        except RuntimeError as exc:
            binaries[name] = None
            failures.append(str(exc))

    modules = report["python_modules"]
    assert isinstance(modules, dict)
    for name in ("traci", "sumolib"):
        try:
            module = __import__(name)
            version = getattr(module, "__version__", None)
            modules[name] = version if version and version != "0.0.0" else "import ok"
        except ImportError as exc:
            modules[name] = None
            failures.append(f"{name}: {exc}")

    files = report["files"]
    assert isinstance(files, dict)
    for relative in FILES:
        path = ROOT / relative
        files[relative] = path.is_file()
        if not path.is_file():
            failures.append(f"missing file: {relative}")

    report["ok"] = not failures
    report["failures"] = failures
    print(json.dumps(report, indent=2))
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
