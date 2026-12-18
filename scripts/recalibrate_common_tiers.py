#!/usr/bin/env python3
"""
Recalibrates excessive Common (`plankton`) answer counts across Checking & Dev questions
so Common is strictly super-common household knowledge:
  - n < 50:     1..3 common
  - 50..299:    2..7 common
  - 300..1999:  5..18 common
  - 2000+:      10..50 common MAX (never >= 100!)

Preserves existing answer popularity ordering (`TIER_RANK` then index) and existing `krillion` answers,
and never modifies Prod (`source/questions/`) unless `--include-prod` is explicitly passed.
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TIERS = ["plankton", "tooclever", "schooler", "rare", "deepcut", "krillion"]
TIER_RANK = {t: i for i, t in enumerate(TIERS)}


def compute_common_cap(n: int) -> int:
    if n <= 0:
        return 0
    if n < 50:
        return max(1, min(3, round(n * 0.05)))
    if n < 300:
        return max(2, min(7, round(n * 0.025)))
    if n < 2000:
        return max(5, min(18, round(n * 0.01)))
    return max(10, min(50, round(n * 0.003)))


def recalibrate_file(path: str) -> tuple[bool, int, int, int]:
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    answers = data.get("answers")
    if not isinstance(answers, list) or len(answers) == 0:
        return False, 0, 0, 0

    n = len(answers)
    cap = compute_common_cap(n)
    old_plankton = sum(1 for a in answers if isinstance(a, dict) and a.get("tier") == "plankton")
    missing_or_invalid = sum(1 for a in answers if not isinstance(a, dict) or a.get("tier") not in TIER_RANK)

    if old_plankton <= cap and missing_or_invalid == 0:
        return False, n, old_plankton, old_plankton

    # Sort indices by existing tier rank (most familiar first) then original position
    indexed = []
    for idx, item in enumerate(answers):
        obj = {"text": str(item), "aliases": []} if not isinstance(item, dict) else item
        answers[idx] = obj
        r = TIER_RANK.get(obj.get("tier", "schooler"), 2)
        indexed.append((r, idx))
    indexed.sort()

    existing_krillion = [idx for r, idx in indexed if answers[idx].get("tier") == "krillion"]
    krillion_c = len(existing_krillion) if 1 <= len(existing_krillion) <= 6 else min(4, max(1, round(n * 0.003)))
    plankton_c = min(max(1, n - krillion_c), cap)
    rem = max(0, n - krillion_c - plankton_c)

    weights = [14, 30, 34, 22]  # tooclever, schooler, rare, deepcut
    mid = [(rem * w) // 100 for w in weights]
    mid[2] += rem - sum(mid)

    tier_plan = (
        ["plankton"] * plankton_c
        + ["tooclever"] * mid[0]
        + ["schooler"] * mid[1]
        + ["rare"] * mid[2]
        + ["deepcut"] * mid[3]
        + ["krillion"] * krillion_c
    )
    for (_, orig_idx), new_tier in zip(indexed, tier_plan):
        answers[orig_idx]["tier"] = new_tier

    data["totalDistinct"] = n
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")

    return True, n, old_plankton, plankton_c


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--include-prod", action="store_true", help="Also recalibrate source/questions (off by default)")
    args = ap.parse_args()

    dirs = [ROOT / "staging" / "hourly-vetting", ROOT / "source" / "dev" / "questions"]
    if args.include_prod:
        dirs.append(ROOT / "source" / "questions")

    changed = 0
    for d in dirs:
        for p in sorted(glob.glob(str(d / "*.json"))):
            if os.path.basename(p) == "_index.json":
                continue
            did_change, n, before_p, after_p = recalibrate_file(p)
            if did_change:
                changed += 1
                print(f"Recalibrated {os.path.basename(p)} ({n} ans): plankton {before_p} -> {after_p}")

    subprocess.run([sys.executable, str(ROOT / "scripts" / "dedupe_bank.py"), "--fix"], cwd=str(ROOT), check=True)
    print(f"Done: recalibrated {changed} question file(s) and rebuilt _index.json.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
