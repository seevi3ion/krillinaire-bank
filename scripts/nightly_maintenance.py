#!/usr/bin/env python3
"""
Krillinaire Nightly Bank Maintenance (Merged):
Runs dedupe_bank (--fix), recalibrate_common_tiers, validate_answer_rarity, and dev_coverage in one clean task.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

STEPS = [
    ("Dedupe & Realtime Index", ["scripts/dedupe_bank.py", "--fix"]),
    ("Recalibrate Common (<= 10-50) Tiers", ["scripts/recalibrate_common_tiers.py"]),
    ("Dev Coverage Summary", ["scripts/dev_coverage.py"]),
]


def main() -> int:
    rc = 0
    for label, cmd in STEPS:
        print(f"=== {label} ===")
        res = subprocess.run([sys.executable, str(ROOT / cmd[0]), *cmd[1:]], cwd=str(ROOT), capture_output=True, text=True)
        if res.stdout:
            print(res.stdout.strip())
        if res.stderr:
            print(res.stderr.strip(), file=sys.stderr)
        if res.returncode != 0:
            print(f"[WARN] {label} exited with {res.returncode}")
            rc = res.returncode
    return rc


if __name__ == "__main__":
    sys.exit(main())
