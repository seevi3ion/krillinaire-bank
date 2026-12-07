#!/usr/bin/env python3
"""
Zero-token Daily Sync: Fetches today's prompts from https://krillion.io/api/today
and adds any new, non-duplicate prompts cleanly to staging/unapproved_ideas.json
with flare="from krillion.io" (never injects blind/off-topic Wikipedia guesses).

Designed to run via Windows Task Scheduler every 24 hours.
"""
import glob
import json
import os
import re
import subprocess
import sys
import urllib.request
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IDEAS_PATH = os.path.join(ROOT, "staging", "unapproved_ideas.json")
PROD_DIR = os.path.join(ROOT, "source", "questions")
DEV_DIR = os.path.join(ROOT, "source", "dev", "questions")
STAGING_DIR = os.path.join(ROOT, "staging", "hourly-vetting")
API_URL = "https://krillion.io/api/today"
UA = "KrillinaireDailySync/1.0 (playvisionstudios@gmail.com)"


def norm_prompt(text: str) -> str:
    s = (text or "").strip().lower()
    s = re.sub(r"^name\s+(an?|the)\s+", "", s)
    s = re.sub(r"[^a-z0-9]+", " ", s).strip()
    return s


def guess_pack(prompt: str) -> str:
    # Strip parentheticals like "(in any country)" or "(towns count too)" before classifying
    p = re.sub(r"\([^)]*\)", "", (prompt or "")).lower()
    if re.search(r"\b(app|app store|brand|headphones|earbuds|product|company|food|drink|dish|lawyer|law)\b", p):
        return "daily"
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


def collect_existing_prompts() -> set[str]:
    seen = set()
    for folder in (PROD_DIR, DEV_DIR, STAGING_DIR):
        for p in glob.glob(os.path.join(folder, "*.json")):
            if os.path.basename(p) == "_index.json":
                continue
            try:
                with open(p, "r", encoding="utf-8") as f:
                    d = json.load(f)
                k = norm_prompt(d.get("prompt", ""))
                if k:
                    seen.add(k)
            except Exception:
                pass
    return seen


def main():
    run(["git", "pull", "--rebase", "--autostash", "origin", "main"], check=False)

    req = urllib.request.Request(API_URL, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    date_str = data.get("date") or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    prompts = data.get("prompts") or []
    if not prompts:
        print("No prompts returned from krillion.io/api/today.")
        return 0

    existing = collect_existing_prompts()
    ideas = []
    if os.path.exists(IDEAS_PATH):
        with open(IDEAS_PATH, "r", encoding="utf-8") as f:
            ideas = json.load(f)
    for it in ideas:
        k = norm_prompt(it.get("prompt", ""))
        if k:
            existing.add(k)

    added = 0
    for idx, item in enumerate(prompts, start=1):
        text = (item.get("text") or "").strip()
        k = norm_prompt(text)
        if not text or k in existing:
            continue
        existing.add(k)
        ideas.insert(0, {
            "pack": guess_pack(text),
            "prompt": text,
            "approved": False,
            "flare": "from krillion.io",
            "source": API_URL,
            "fetchedDate": date_str,
        })
        added += 1

    if added == 0:
        print(f"No new unique krillion.io prompts for {date_str}.")
        return 0

    with open(IDEAS_PATH, "w", encoding="utf-8") as f:
        json.dump(ideas, f, indent=2, ensure_ascii=False)
        f.write("\n")

    run(["git", "add", "staging/unapproved_ideas.json"])
    run(["git", "commit", "-m", f"chore(krillion-io): add {added} daily prompts for {date_str} to ideas"])
    run(["git", "push", "origin", "main"])
    print(f"SUCCESS: Added {added} unique krillion.io prompts for {date_str} to staging/unapproved_ideas.json.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
