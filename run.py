#!/usr/bin/env python3
"""Baslatici: paketi kurmadan `python3 run.py ...` ile calistirir."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from n4bar.cli import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
