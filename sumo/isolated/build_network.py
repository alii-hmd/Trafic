#!/usr/bin/env python3
"""Rebuild sumo/isolated/intersection.net.xml from the node and edge sources.

netconvert writes a comment header that carries the build timestamp and the
absolute paths used for the build. That makes two builds of the same sources
differ byte for byte. The header is removed after a successful build so the
checked file depends only on the sources.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
NETCONVERT = shutil.which("netconvert")
OUTPUT = os.path.join(HERE, "intersection.net.xml")


def strip_build_header(path: str) -> None:
    """Remove the netconvert generation comment from the output file."""
    with open(path, encoding="utf-8") as handle:
        text = handle.read()
    start = text.find("<!-- generated on")
    if start == -1:
        return
    end = text.find("-->", start)
    if end == -1:
        raise RuntimeError("unterminated generation comment in network file")
    cleaned = text[:start] + text[end + len("-->") :].lstrip("\n")
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(cleaned)


def main() -> int:
    if NETCONVERT is None:
        print("netconvert not found on PATH", file=sys.stderr)
        return 1
    command = [
        NETCONVERT,
        "--node-files", os.path.join(HERE, "intersection.nod.xml"),
        "--edge-files", os.path.join(HERE, "intersection.edg.xml"),
        "--tllogic-files", os.path.join(HERE, "intersection.tll.xml"),
        "--output-file", OUTPUT,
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
