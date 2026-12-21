#!/usr/bin/env python3
"""Build the two-intersection network from its declarative XML sources.

Mirrors sumo/isolated/build_network.py: the netconvert generation header is
removed after a successful build so repeated builds are byte identical.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))

from src.sumo_env import binary_path  # noqa: E402

OUTPUT = HERE / "two_intersections.net.xml"


def strip_build_header(path: Path) -> None:
    """Remove the netconvert generation comment from the output file."""
    text = path.read_text(encoding="utf-8")
    start = text.find("<!-- generated on")
    if start == -1:
        return
    end = text.find("-->", start)
    if end == -1:
        raise RuntimeError("unterminated generation comment in network file")
    cleaned = text[:start] + text[end + len("-->") :].lstrip("\n")
    path.write_text(cleaned, encoding="utf-8")


def main() -> int:
    command = [
        binary_path("netconvert"),
        "--node-files", str(HERE / "two_intersections.nod.xml"),
        "--edge-files", str(HERE / "two_intersections.edg.xml"),
        "--tllogic-files", str(HERE / "two_intersections.tll.xml"),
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
