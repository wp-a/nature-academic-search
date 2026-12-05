#!/usr/bin/env python3
"""Compatibility wrapper for the packaged multi-source citation downloader."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from nature_academic_search.citation import *  # noqa: E402,F403
from nature_academic_search.citation import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
