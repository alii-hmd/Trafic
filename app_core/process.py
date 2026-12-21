"""Detached native GUI launch helpers.

Streamlit reruns must not block on a long-running sumo-gui session, so the GUI
scripts are launched as separate OS processes with their own log file. The
dashboard reports the PID and log path and never embeds an animation.
"""

from __future__ import annotations

import os
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

from app_core.paths import ROOT, display_path, project_path


@dataclass(frozen=True)
class LaunchedProcess:
    pid: int
    log_path: Path
    command: tuple[str, ...]

    @property
    def log_label(self) -> str:
        return display_path(self.log_path)


def launch_detached(command: Sequence[str], log_path: str | Path) -> LaunchedProcess:
    """Start a command in a detached process and redirect its output to a log."""
    log = project_path(log_path)
    log.parent.mkdir(parents=True, exist_ok=True)
    handle = log.open("a", encoding="utf-8")
    creationflags = 0
    if os.name == "nt":
        creationflags = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0) | getattr(
            subprocess, "DETACHED_PROCESS", 0
        )
    kwargs: dict[str, object] = {
        "cwd": ROOT,
        "stdout": handle,
        "stderr": subprocess.STDOUT,
        "stdin": subprocess.DEVNULL,
        "creationflags": creationflags,
    }
    if os.name != "nt":
        kwargs["start_new_session"] = True
    process = subprocess.Popen([str(part) for part in command], **kwargs)  # noqa: S603
    handle.close()
    return LaunchedProcess(process.pid, log, tuple(str(part) for part in command))


def read_log_tail(log_path: str | Path, lines: int = 30) -> str:
    """Return the last lines of a launch log without failing when it is absent."""
    log = project_path(log_path)
    if not log.is_file():
        return "No log written yet."
    try:
        content = log.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError as exc:
        return f"Could not read log: {exc}"
    return "\n".join(content[-lines:]) if content else "Log is empty."


def log_path_for(method_key: str, seed: int) -> Path:
    """Return the standard per-method GUI log location."""
    return ROOT / f"results/gui-logs/{method_key}-seed-{seed}.log"


def python_executable() -> str:
    """Return the active Python executable."""
    return sys.executable or "python"
