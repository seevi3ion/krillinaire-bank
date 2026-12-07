#!/usr/bin/env python3
"""
Zero-token Daily Sync: Fetches today's prompts from https://krillion.io/api/today,
stages them in staging/hourly-vetting/ with flare="from krillion.io",
runs scripts/dedupe_bank.py --fix to block duplicates & rebuild _index.json,
and commits + pushes to seevi3ion/krillinaire-bank main.

Designed to run via Windows Task Scheduler every 24 hours.
"""
import json
import os
import re
import subprocess
import sys
import urllib.request
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STAGING_DIR = os.path.join(ROOT, "staging", "hourly-vetting")
API_URL = "https://krillion.io/api/today"


def guess_pack(prompt: str) -> str:
    p = (prompt or "").lower()
    if re.search(r"\b(movie|film|tv show|series|actor|actress|director|cinema|netflix|disney|anime|cartoon)\b", p):
        return "cinema"
    if re.search(r"\b(city|country|state|capital|river|mountain|ocean|sea|island|continent|border|europe|asia|africa|china|russia)\b", p):
        return "geography"
    if re.search(r"\b(planet|element|animal|species|science|biology|chemistry|physics|medical|dentist|organ|bone|disease|drug)\b", p):
        return "science"
    if re.search(r"\b(sport|nba|nfl|mlb|nhl|olympic|soccer|football|tennis|golf|baseball|basketball|athlete|team)\b", p):
        return "sports"
    if re.search(r"\b(word|letter|verb|noun|adjective|slang|rhyme|palindrome|acronym|idiom|phrase)\b", p):
        return "words"
    return "daily"


def run(cmd, check=True):
    res = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    if check and res.returncode != 0:
        raise RuntimeError(f"Command failed: {' '.join(cmd)}\n{res.stdout}\n{res.stderr}")
    return res


def main():
    os.makedirs(STAGING_DIR, exist_ok=True)

    # 1. Pull latest bank
    run(["git", "pull", "--rebase", "--autostash", "origin", "main"], check=False)

    # 2. Fetch today's prompts from krillion.io
    req = urllib.request.Request(API_URL, headers={"User-Agent": "KrillinaireDailySync/1.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    date_str = data.get("date") or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    prompts = data.get("prompts") or []
    if not prompts:
        print("No prompts returned from krillion.io/api/today.")
        return 0

    written = 0
    for idx, item in enumerate(prompts, start=1):
        text = (item.get("text") or "").strip()
        pid = (item.get("id") or f"p{idx}").strip()
        if not text:
            continue
        fname = f"krillion-io-{date_str}-{idx:02d}.json"
        fpath = os.path.join(STAGING_DIR, fname)
        payload = {
            "prompt": text,
            "pack": guess_pack(text),
            "flare": "from krillion.io",
            "source": API_URL,
            "sourceAuthoringId": f"krillion-io-{date_str}-{pid}",
            "dayNumber": data.get("dayNumber"),
            "fetchedAt": datetime.now(timezone.utc).isoformat(),
            "answers": []
        }
        with open(fpath, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2, ensure_ascii=False)
            f.write("\n")
        written += 1

    # 3. Dedupe against Prod, Dev, and Staged & rebuild _index.json
    dedupe = run([sys.executable, os.path.join(ROOT, "scripts", "dedupe_bank.py"), "--fix"])
    print(dedupe.stdout.strip())

    # 4. Commit & push if anything changed
    status = run(["git", "status", "--porcelain", "staging/hourly-vetting"]).stdout.strip()
    if not status:
        print(f"No new unique questions for {date_str} (all already in bank).")
        return 0

    run(["git", "add", "staging/hourly-vetting"])
    run(["git", "commit", "-m", f"chore(krillion-io): stage daily prompts for {date_str}"])
    run(["git", "push", "origin", "main"])
    print(f"SUCCESS: Synced {written} krillion.io prompts for {date_str} and pushed to main.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
