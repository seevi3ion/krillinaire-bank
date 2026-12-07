#!/usr/bin/env python3
"""
Zero-token Daily Sync:
1. Fetches today's prompts from https://krillion.io/api/today
2. Fetches all real popularity-ranked answers from https://krillion.io/api/answer-popularity?date=YYYY-MM-DD
3. Sorts answers from most popular -> rarest, stages each question in staging/hourly-vetting/
   with flare="from krillion.io"
4. Runs scripts/dedupe_bank.py --fix to block duplicates & rebuild _index.json
5. Commits & pushes to seevi3ion/krillinaire-bank main.

Runs automatically every 24 hours via Windows Task Scheduler (Krillinaire-Daily-KrillionIO-Sync).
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
TODAY_URL = "https://krillion.io/api/today"
POP_URL_TMPL = "https://krillion.io/api/answer-popularity?date={date}"
UA = "KrillinaireDailySync/1.0"


def norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (text or "").lower()).strip()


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


def fetch_json(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=25) as resp:
        return json.loads(resp.read().decode("utf-8"))


def run(cmd, check=True):
    res = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    if check and res.returncode != 0:
        raise RuntimeError(f"Command failed: {' '.join(cmd)}\n{res.stdout}\n{res.stderr}")
    return res


def main():
    os.makedirs(STAGING_DIR, exist_ok=True)
    run(["git", "pull", "--rebase", "--autostash", "origin", "main"], check=False)

    today = fetch_json(TODAY_URL)
    date_str = today.get("date") or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    prompts = today.get("prompts") or []
    if not prompts:
        print("No prompts returned from krillion.io/api/today.")
        return 0

    pop_url = POP_URL_TMPL.format(date=date_str)
    pop_data = fetch_json(pop_url)
    pop_prompts = pop_data.get("prompts") or {}

    written = 0
    for idx, item in enumerate(prompts, start=1):
        pid = (item.get("id") or f"p{idx}").strip()
        text = (item.get("text") or "").strip()
        if not text:
            continue

        raw_map = pop_prompts.get(pid) or {}
        # Sort answers from most popular -> rarest
        sorted_items = sorted(raw_map.items(), key=lambda kv: (-int(kv[1]), kv[0].lower()))
        seen = set()
        answers = []
        for ans_text, count in sorted_items:
            clean_ans = str(ans_text).strip()
            nk = norm(clean_ans)
            if not clean_ans or not nk or nk in seen:
                continue
            seen.add(nk)
            answers.append({
                "text": clean_ans,
                "aliases": [],
                "popularity": int(count),
                "source": "https://krillion.io",
            })

        fname = f"krillion-io-{date_str}-{idx:02d}.json"
        fpath = os.path.join(STAGING_DIR, fname)
        payload = {
            "prompt": text,
            "pack": guess_pack(text),
            "flare": "from krillion.io",
            "source": pop_url,
            "sourceAuthoringId": f"krillion-io-{date_str}-{pid}",
            "dayNumber": today.get("dayNumber"),
            "fetchedAt": datetime.now(timezone.utc).isoformat(),
            "answers": answers,
        }
        with open(fpath, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))
        print(f"  {fname}: {len(answers):,} answers | [{payload['pack']}] {text}", flush=True)
        written += 1

    dedupe = run([sys.executable, os.path.join(ROOT, "scripts", "dedupe_bank.py"), "--fix"])
    print(dedupe.stdout.strip())

    status = run(["git", "status", "--porcelain", "staging/hourly-vetting", "source/dev/questions/_index.json"]).stdout.strip()
    if not status:
        print(f"No new unique questions for {date_str}.")
        return 0

    run(["git", "add", "staging/hourly-vetting", "source/dev/questions/_index.json"])
    run(["git", "commit", "-m", f"chore(krillion-io): stage {written} daily questions with popularity-ranked answers ({date_str})"])
    run(["git", "push", "origin", "main"])
    print(f"SUCCESS: Synced {written} krillion.io questions with real popularity-ranked answers for {date_str}!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
