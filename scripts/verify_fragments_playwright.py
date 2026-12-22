#!/usr/bin/env python3
"""Deprecated wrapper — fragment scroll/like checks live in e2e/ now."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    print(
        "scripts/verify_fragments_playwright.py now delegates to pytest e2e.\n"
        "Prefer: pytest e2e   or   ./scripts/run_e2e.sh",
        file=sys.stderr,
    )
    return subprocess.call(
        [
            sys.executable,
            "-m",
            "pytest",
            str(ROOT / "e2e" / "test_browse.py"),
            str(ROOT / "e2e" / "test_memes.py"),
            "-k",
            "infinite_scroll or like",
        ],
        cwd=ROOT,
    )


if __name__ == "__main__":
    raise SystemExit(main())
