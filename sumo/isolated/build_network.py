#!/usr/bin/env python3
"""Rebuild sumo/isolated/intersection.net.xml from the node and edge sources."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
NETCONVERT = shutil.which("netconvert")


def main() -> int:
    if NETCONVERT is None:
        print("netconvert not found on PATH", file=sys.stderr)
        return 1
    command = [
        NETCONVERT,
        "--node-files", os.path.join(HERE, "intersection.nod.xml"),
        "--edge-files", os.path.join(HERE, "intersection.edg.xml"),
        "--tllogic-files", os.path.join(HERE, "intersection.tll.xml"),
        "--output-file", os.path.join(HERE, "intersection.net.xml"),
        "--no-turnarounds", "true",
        "--tls.default-type", "static",
        "--tls.guess", "false",
    ]
    print(" ".join(command))
    result = subprocess.run(command, check=False)
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
