#!/usr/bin/env python3
"""Codex skill wrapper for Agent Portability Kit.

This wrapper prefers an installed `agent_portability_kit` package. When run from
this repository checkout, it also supports importing from ../../src.
"""
from __future__ import annotations

import sys
from pathlib import Path

here = Path(__file__).resolve()
for candidate in [here.parents[3] / "src", here.parents[2] / "src", Path.cwd() / "src"]:
    if (candidate / "agent_portability_kit" / "cli.py").exists():
        sys.path.insert(0, str(candidate))
        break

from agent_portability_kit.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
