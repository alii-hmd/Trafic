#!/usr/bin/env python3
"""Build the one-lane sanity-check network from declarative XML sources."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))

from src.sumo_env import binary_path  # noqa: E402

OUTPUT = HERE / "single_lane.net.xml"


def strip_build_header(path: Path) -> None:
    """Remove netconvert's timestamped generation comment."""
    text = path.read_text(encoding="utf-8")
    start = text.find("<!-- generated on")
    if start == -1:
        return
    end = text.find("-->", start)
    if end == -1:
        raise RuntimeError("unterminated generation comment in network file")
    path.write_text(text[:start] + text[end + len("-->") :].lstrip("\n"), encoding="utf-8")


def main() -> int:
    command = [
        binary_path("netconvert"),
        "--node-files", str(HERE / "single_lane.nod.xml"),
        "--edge-files", str(HERE / "single_lane.edg.xml"),
        "--connection-files", str(HERE / "single_lane.cnn.xml"),
        "--tllogic-files", str(HERE / "single_lane.tll.xml"),
        "--output-file", str(OUTPUT),
        "--no-turnarounds", "true",
        "--tls.default-type", "static",
        "--tls.guess", "false",
    ]
    print(" ".join(command))
    result = subprocess.run(command, check=False)
    if result.returncode != 0:
        return result.returncode
    strip_build_header(OUTPUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
