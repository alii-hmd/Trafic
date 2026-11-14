"""Locate SUMO and make its Python tools importable.

The eclipse-sumo wheel installed in the environment is used by default on
Linux, macOS and Windows. When the wheel is absent, an existing installation is
used through SUMO_HOME or the system path.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path


def _wheel_home() -> Path | None:
    """Return the SUMO home of the eclipse-sumo wheel, if it is installed."""
    try:
        import sumo as package
    except ImportError:
        return None
    home = Path(package.SUMO_HOME)
    if (home / "tools").is_dir() and (home / "bin").is_dir():
        return home
    return None


def sumo_home() -> Path:
    """Return the SUMO home directory and export it for child processes."""
    home = _wheel_home()
    if home is None:
        value = os.environ.get("SUMO_HOME")
        if not value:
            raise RuntimeError(
                "SUMO not found: install eclipse-sumo or set SUMO_HOME"
            )
        home = Path(value)
        if not (home / "tools").is_dir():
            raise RuntimeError(f"{home} does not contain a tools directory")
    os.environ["SUMO_HOME"] = str(home)
    return home


def add_tools_to_path() -> Path:
    """Prepend the SUMO tools directory to sys.path and return SUMO_HOME."""
    home = sumo_home()
    tools = str(home / "tools")
    if tools not in sys.path:
        sys.path.insert(0, tools)
    return home


def binary_path(name: str) -> str:
    """Return the path of a SUMO binary, preferring the installed wheel."""
    suffix = ".exe" if os.name == "nt" else ""
    try:
        home = sumo_home()
    except RuntimeError:
        home = None
    if home is not None:
        candidate = home / "bin" / f"{name}{suffix}"
        if candidate.is_file():
            return str(candidate)
    found = shutil.which(name)
    if found is not None:
        return found
    raise RuntimeError(f"{name} not found in the SUMO package or on PATH")


def binary_version(name: str) -> str:
    """Return the first line of the binary version output."""
    executable = name if os.path.isabs(name) else binary_path(name)
    output = subprocess.run(
        [executable, "--version"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    return output.splitlines()[0].strip()
