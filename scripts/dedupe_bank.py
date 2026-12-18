#!/usr/bin/env python3
"""
Krillinaire Bank Duplicate-Question Guard & Staging Index Rebuilder.
Ensures NO duplicate prompts exist across:
  1. source/questions/       (Prod — highest priority, never auto-deleted)
  2. source/dev/questions/   (Dev — second priority)
  3. staging/hourly-vetting/ (Staged — duplicates of Prod/Dev/earlier Staged are rejected or removed with --fix)

Usage:
  python scripts/dedupe_bank.py          # Check only (exit 1 if duplicates found)
  python scripts/dedupe_bank.py --fix    # Remove duplicate staged files & rebuild _index.json
"""
import argparse
import glob
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROD_DIR = os.path.join(ROOT, "source", "questions")
DEV_DIR = os.path.join(ROOT, "source", "dev", "questions")
STAGING_DIR = os.path.join(ROOT, "staging", "hourly-vetting")
INDEX_PATH = os.path.join(STAGING_DIR, "_index.json")
DEV_INDEX_PATH = os.path.join(DEV_DIR, "_index.json")


def norm_prompt(text: str) -> str:
    s = (text or "").strip().lower()
    s = re.sub(r"^name\s+(an?|the)\s+", "", s)
    s = re.sub(r"[^a-z0-9]+", " ", s).strip()
    return s


BAD_ANS_RE = re.compile(
    r"^(list of |lists of |category:|template:|portal:|index of |outline of |timeline of |history of |bibliography of |wikipedia:|file:)"
    r"|\b(disambiguation|in fiction|in popular culture|stub|navbox)\b",
    re.I,
)


def audit_answers(answers: list) -> str:
    """Sample answers across rarity tiers (top, mid, bottom) to flag out-of-scope/meta garbage."""
    if not answers:
        return "out_of_scope"
    n = len(answers)
    # Sample 6 from top (common), 6 from middle (rare), 6 from bottom (deepcut/krillion)
    idxs = sorted(set(
        list(range(min(6, n)))
        + list(range(max(0, n // 2 - 3), min(n, n // 2 + 3)))
        + list(range(max(0, n - 6), n))
    ))
    bad = 0
    for i in idxs:
        a = answers[i]
        txt = a.get("text", "") if isinstance(a, dict) else str(a)
        if not txt or len(txt) > 85 or BAD_ANS_RE.search(txt):
            bad += 1
    if bad >= 2:
        return "out_of_scope"
    return "double_checked"


VALID_TIERS = ("plankton", "tooclever", "schooler", "rare", "deepcut", "krillion")


def compute_tier_counts(answers: list) -> dict:
    counts = {t: 0 for t in VALID_TIERS}
    for a in answers:
        t = a.get("tier", "plankton") if isinstance(a, dict) else "plankton"
        if t not in counts:
            t = "plankton"
        counts[t] += 1
    return counts


def load_json(path: str):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fix", action="store_true", help="Remove duplicate staged files and rebuild _index.json")
    args = ap.parse_args()

    seen = {}  # norm_prompt -> (bucket, filename)
    duplicates = []

    # 1. Prod
    for p in sorted(glob.glob(os.path.join(PROD_DIR, "*.json"))):
        d = load_json(p)
        k = norm_prompt(d.get("prompt", ""))
        if k:
            seen[k] = ("prod", os.path.basename(p))

    # 2. Dev
    dev_index_entries = []
    for p in sorted(glob.glob(os.path.join(DEV_DIR, "*.json"))):
        fname = os.path.basename(p)
        if fname == "_index.json":
            continue
        d = load_json(p)
        prompt = d.get("prompt", fname)
        k = norm_prompt(prompt)
        if not k:
            continue
        if k in seen:
            duplicates.append(("dev", fname, seen[k]))
        else:
            seen[k] = ("dev", fname)
        ans = d.get("answers") or []
        entry_dev = {
            "file": fname,
            "prompt": prompt,
            "pack": d.get("pack") or d.get("themeId") or "general",
            "totalDistinct": len(ans),
            "tierCounts": compute_tier_counts(ans),
        }
        if d.get("scope"):
            entry_dev["scope"] = d["scope"]
        if d.get("updatedAt") or d.get("devAdmittedAt"):
            entry_dev["updatedAt"] = d.get("updatedAt") or d.get("devAdmittedAt")
        if d.get("doubleChecked"):
            entry_dev["doubleChecked"] = True
        if d.get("flare"):
            entry_dev["flare"] = d["flare"]
        if d.get("limitedScopeAtLimit") or d.get("coverageClass") == "limited":
            entry_dev["limitedScopeAtLimit"] = True
        dev_index_entries.append(entry_dev)

    # 3. Staged
    index_entries = []
    removed = []
    for p in sorted(glob.glob(os.path.join(STAGING_DIR, "*.json"))):
        fname = os.path.basename(p)
        if fname == "_index.json":
            continue
        d = load_json(p)
        prompt = d.get("prompt", fname)
        k = norm_prompt(prompt)
        if k and k in seen:
            duplicates.append(("staging", fname, seen[k]))
            if args.fix:
                os.remove(p)
                removed.append(fname)
                continue
        else:
            if k:
                seen[k] = ("staging", fname)

        ans = d.get("answers") or []
        entry = {
            "file": fname,
            "prompt": prompt,
            "pack": d.get("pack") or d.get("themeId") or "general",
            "totalDistinct": len(ans),
            "tierCounts": compute_tier_counts(ans),
        }
        if d.get("scope"):
            entry["scope"] = d["scope"]
        if d.get("updatedAt") or d.get("fetchedAt"):
            entry["updatedAt"] = d.get("updatedAt") or d.get("fetchedAt")
        if d.get("flare"):
            entry["flare"] = d["flare"]
        if d.get("limitedScopeAtLimit") or d.get("coverageClass") == "limited":
            entry["limitedScopeAtLimit"] = True
        index_entries.append(entry)

    if args.fix:
        index_entries.sort(key=lambda x: x["totalDistinct"], reverse=True)
        with open(INDEX_PATH, "w", encoding="utf-8") as f:
            json.dump(index_entries, f, indent=2, ensure_ascii=False)
            f.write("\n")
        dev_index_entries.sort(key=lambda x: x["totalDistinct"], reverse=True)
        with open(DEV_INDEX_PATH, "w", encoding="utf-8") as f:
            json.dump(dev_index_entries, f, indent=2, ensure_ascii=False)
            f.write("\n")
        print(f"OK: Removed {len(removed)} duplicate staged file(s); rebuilt staging _index.json ({len(index_entries)}) & dev _index.json ({len(dev_index_entries)}).")
        if removed:
            for r in removed:
                print(f"  - removed {r}")
        return 0

    if duplicates:
        print(f"DUPLICATES FOUND ({len(duplicates)}):")
        for bucket, fname, (orig_bucket, orig_file) in duplicates:
            print(f"  [{bucket}] {fname} duplicates [{orig_bucket}] {orig_file}")
        return 1

    print(f"OK: 0 duplicates across Prod, Dev, and {len(index_entries)} staged questions.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
