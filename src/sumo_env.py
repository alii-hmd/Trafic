"""Locate the SUMO installation and make its Python tools importable."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path


def sumo_home() -> Path:
    """Return SUMO_HOME after checking that the tools directory exists."""
    value = os.environ.get("SUMO_HOME")
    if not value:
        raise RuntimeError("SUMO_HOME is not set")
    home = Path(value)
    if not (home / "tools").is_dir():
        raise RuntimeError(f"{home} does not contain a tools directory")
    return home


def add_tools_to_path() -> Path:
    """Prepend $SUMO_HOME/tools to sys.path and return SUMO_HOME."""
    home = sumo_home()
    tools = str(home / "tools")
    if tools not in sys.path:
        sys.path.insert(0, tools)
    return home


def require_binary(name: str) -> str:
    path = shutil.which(name)
    if path is None:
        raise RuntimeError(f"{name} not found on PATH")
    return path


def binary_version(name: str) -> str:
    """Return the first line of the binary version output."""
    output = subprocess.run(
        [require_binary(name), "--version"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    return output.splitlines()[0].strip()
