#!/usr/bin/env python3
"""Launcher: runs the package without installing it, via `python3 run.py ...`."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from n4bar.cli import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
