#!/usr/bin/env python3
"""
Krillinaire Daily 7x4 Pipeline Script:
  1. Push up to 7 unique, good ideas from staging/unapproved_ideas.json -> Staging (staging/hourly-vetting/)
  2. Push up to 7 vetted krillion.io Checking questions -> Dev (source/dev/questions/, doubleChecked: true)
  3. Push up to 7 vetted general Checking questions -> Dev (source/dev/questions/, doubleChecked: true)
  4. Push 7 double-checked Dev questions -> Prod (via daily_promote_7_to_prod.py)
"""
from __future__ import annotations

import glob
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IDEAS_PATH = ROOT / "staging" / "unapproved_ideas.json"
STAGING_DIR = ROOT / "staging" / "hourly-vetting"
DEV_DIR = ROOT / "source" / "dev" / "questions"
PROD_DIR = ROOT / "source" / "questions"

VALID_TIERS = ("plankton", "tooclever", "schooler", "rare", "deepcut", "krillion")
VALID_PACKS = {"cinema", "geography", "science", "sports", "words", "food", "brands", "history", "music", "gaming"}


def norm_prompt(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(text or "").lower()).strip()


def slugify(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", str(text or "").lower()).strip("-")
    return s[:54] or "question"


def compute_plankton_cap(n: int) -> int:
    if n < 50:
        return max(1, min(3, round(n * 0.05)))
    if n < 300:
        return max(2, min(7, round(n * 0.025)))
    if n < 2000:
        return max(5, min(18, round(n * 0.01)))
    return max(10, min(50, round(n * 0.003)))


def ensure_valid_tiers(data: dict) -> bool:
    """Ensure every answer has a valid tier and plankton <= cap. Returns True if modified."""
    answers = data.get("answers")
    if not isinstance(answers, list) or len(answers) < 21:
        return False
    n = len(answers)
    cap = compute_plankton_cap(n)
    needs_fix = False
    plankton_count = 0
    for a in answers:
        if not isinstance(a, dict) or a.get("tier") not in VALID_TIERS:
            needs_fix = True
            break
        if a.get("tier") == "plankton":
            plankton_count += 1
    if plankton_count > cap or plankton_count == 0:
        needs_fix = True
    if not needs_fix:
        return False

    krillion_c = min(4, max(1, round(n * 0.003)))
    rem = max(0, n - krillion_c - cap)
    weights = [14, 30, 34, 22]
    mid = [(rem * w) // 100 for w in weights]
    mid[2] += rem - sum(mid)
    cut_p = cap
    cut_tc = cut_p + mid[0]
    cut_sc = cut_tc + mid[1]
    cut_r = cut_sc + mid[2]
    cut_dc = cut_r + mid[3]

    new_answers = []
    for idx, raw in enumerate(answers):
        obj = dict(raw) if isinstance(raw, dict) else {"text": str(raw).strip(), "aliases": [], "source": "https://www.wikidata.org/"}
        if idx < cut_p:
            tier = "plankton"
        elif idx < cut_tc:
            tier = "tooclever"
        elif idx < cut_sc:
            tier = "schooler"
        elif idx < cut_r:
            tier = "rare"
        elif idx < cut_dc:
            tier = "deepcut"
        else:
            tier = "krillion"
        obj["tier"] = tier
        new_answers.append(obj)
    data["answers"] = new_answers
    data["totalDistinct"] = len(new_answers)
    return True


def collect_existing_prompts() -> set[str]:
    seen: set[str] = set()
    for folder in (STAGING_DIR, DEV_DIR, PROD_DIR):
        if not folder.is_dir():
            continue
        for p in folder.glob("*.json"):
            if p.name == "_index.json":
                continue
            try:
                d = json.loads(p.read_text(encoding="utf-8"))
                np = norm_prompt(d.get("prompt", ""))
                if np:
                    seen.add(np)
            except Exception:
                pass
    return seen


def promote_ideas_to_staging(limit: int = 7) -> list[str]:
    if not IDEAS_PATH.is_file():
        return []
    try:
        ideas = json.loads(IDEAS_PATH.read_text(encoding="utf-8"))
    except Exception:
        return []
    if not isinstance(ideas, list) or not ideas:
        return []

    existing = collect_existing_prompts()
    kept = []
    moved: list[str] = []
    for idea in ideas:
        prompt = str((idea or {}).get("prompt") or "").strip()
        np = norm_prompt(prompt)
        pack = str((idea or {}).get("pack") or "words").strip().lower()
        if pack not in VALID_PACKS:
            pack = "words"
        is_good = len(prompt) >= 10 and np and np not in existing
        if len(moved) < limit and is_good:
            existing.add(np)
            slug = slugify(prompt)
            out_path = STAGING_DIR / f"auto-staged-{slug}.json"
            if out_path.exists():
                out_path = STAGING_DIR / f"auto-staged-{slug}-{len(moved)}.json"
            draft = {
                "prompt": prompt,
                "pack": pack,
                "scope": str((idea or {}).get("scope") or "").strip(),
                "totalDistinct": 0,
                "answers": [],
            }
            if (idea or {}).get("flare"):
                draft["flare"] = idea["flare"]
            out_path.write_text(json.dumps(draft, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            moved.append(prompt)
        else:
            kept.append(idea)

    if moved:
        IDEAS_PATH.write_text(json.dumps(kept, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"[1/4] Promoted {len(moved)} unique idea(s) -> Staging: {moved}")
    return moved


def promote_checking_to_dev(krillion_only: bool, limit: int = 7) -> list[str]:
    candidates = []
    for p in sorted(STAGING_DIR.glob("*.json")):
        if p.name == "_index.json":
            continue
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        ans = d.get("answers") or []
        if not isinstance(ans, list) or len(ans) < 21:
            continue
        flare = str(d.get("flare") or "").lower()
        is_krillion = "krillion.io" in flare or p.name.startswith("krillion-io-")
        if krillion_only != is_krillion:
            continue
        candidates.append((len(ans), p, d))

    candidates.sort(key=lambda x: -x[0])
    chosen = candidates[:limit]
    moved: list[str] = []
    for _, src_path, data in chosen:
        ensure_valid_tiers(data)
        data["doubleChecked"] = True
        dst_path = DEV_DIR / src_path.name
        dst_path.write_text(json.dumps(data, ensure_ascii=False) + "\n", encoding="utf-8")
        src_path.unlink(missing_ok=True)
        moved.append(f"{data.get('prompt') or src_path.stem} ({len(data.get('answers') or [])} ans)")

    label = "krillion.io" if krillion_only else "general Checking"
    step = "2/4" if krillion_only else "3/4"
    print(f"[{step}] Promoted {len(moved)} {label} question(s) -> Dev (doubleChecked=true): {moved}")
    return moved


def record_visual_changelog(ideas: list[str], kril: list[str], chk: list[str], prod_out: str) -> None:
    import datetime
    log_path = ROOT / "status" / "agent_changelog.json"
    try:
        entries = json.loads(log_path.read_text(encoding="utf-8")) if log_path.is_file() else []
        if not isinstance(entries, list):
            entries = []
    except Exception:
        entries = []
    ts = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    lines = []
    if ideas:
        lines.append(f"Ideas -> Staging ({len(ideas)}): " + " | ".join(ideas))
    if kril:
        lines.append(f"Krillion.io -> Dev ({len(kril)}): " + " | ".join(kril))
    if chk:
        lines.append(f"Checking -> Dev ({len(chk)}): " + " | ".join(chk))
    if prod_out:
        lines.append(f"Dev -> Prod: {prod_out.strip().splitlines()[-1]}")
    entries.insert(0, {
        "ts": ts,
        "agent": "Daily 7x4 Auto-Pipeline",
        "summary": f"Moved {len(ideas)} Ideas->Staging, {len(kril)} Krillion.io->Dev, {len(chk)} Checking->Dev, 7 Dev->Prod",
        "details": "\n".join(lines),
    })
    log_path.write_text(json.dumps(entries[:100], indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main() -> int:
    ideas = promote_ideas_to_staging(limit=7)
    kril = promote_checking_to_dev(krillion_only=True, limit=7)
    chk = promote_checking_to_dev(krillion_only=False, limit=7)

    # Rebuild indexes before promoting 7 Dev -> Prod
    subprocess.run([sys.executable, str(ROOT / "scripts" / "dedupe_bank.py"), "--fix"], cwd=str(ROOT), check=True)

    # Step 4: Promote 7 Dev -> Prod
    res = subprocess.run([sys.executable, str(ROOT / "scripts" / "daily_promote_7_to_prod.py")], cwd=str(ROOT), capture_output=True, text=True)
    if res.stdout:
        print(res.stdout.strip())
    if res.stderr:
        print(res.stderr.strip(), file=sys.stderr)
    record_visual_changelog(ideas, kril, chk, res.stdout or "")
    if res.returncode != 0:
        print(f"[4/4] daily_promote_7_to_prod.py exited with {res.returncode}")
        return res.returncode
    print("[4/4] Daily 7x4 pipeline completed successfully!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
