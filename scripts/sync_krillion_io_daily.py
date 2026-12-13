#!/usr/bin/env python3
"""
Zero-token Daily Sync:
1. Fetches today's prompts from https://krillion.io/api/today
2. Fetches all real popularity-ranked answers from https://krillion.io/api/answer-popularity?date=YYYY-MM-DD
3. Sorts answers from most popular -> rarest, assigns persisted bell-curve per-answer `tier`,
   assigns a real category (never 'daily'), writes the date into `scope`, and stages in staging/hourly-vetting/
   with flare="from krillion.io"
4. Validates every saved question with scripts/validate_answer_rarity.py
5. Runs scripts/dedupe_bank.py --fix to block duplicates & rebuild _index.json
6. Commits & pushes to seevi3ion/krillinaire-bank main.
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
UA = "KrillinaireDailySync/2.0"
TIERS = ["plankton", "tooclever", "schooler", "rare", "deepcut", "krillion"]


def norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (text or "").lower()).strip()


def assign_bell_curve_tiers(n: int) -> list[str]:
    """Bell-curve probability distribution (always fewer Common than Rare, 1-4 krillion)."""
    if n <= 0:
        return []
    krillion_c = min(4, max(1, round(n * 0.004)))
    rem = max(0, n - krillion_c)
    weights = [10, 20, 28, 26, 16]
    counts = [(rem * w) // 100 for w in weights]
    counts[2] += rem - sum(counts)
    counts.append(krillion_c)
    out: list[str] = []
    for tier, c in zip(TIERS, counts):
        out.extend([tier] * c)
    return out


def guess_pack(prompt: str) -> str:
    # Real categories ONLY — 'daily' is NEVER a question category!
    p = re.sub(r"\([^)]*\)", "", (prompt or "")).lower()
    if re.search(r"\b(video game|board game|card game|console|pokemon|minecraft|nintendo|playstation|xbox|esports)\b", p):
        return "gaming"
    if re.search(r"\b(band|singer|musician|song|album|rapper|instrument|genre|composer|pop star|music)\b", p):
        return "music"
    if re.search(r"\b(food|drink|dish|fruit|vegetable|cheese|pasta|pizza|dessert|cuisine|cake|pie|sausage|bread|sauce|snack|cocktail|coffee|tea)\b", p):
        return "food"
    if re.search(r"\b(brand|company|car|vehicle|app|app store|phone|watch|fashion|shoe|sneaker|headphones|earbuds|product|store|chain|airline|restaurant)\b", p):
        return "brands"
    if re.search(r"\b(movie|film|tv show|series|actor|actress|director|cinema|netflix|disney|anime|cartoon|sitcom|protagonist|character)\b", p):
        return "cinema"
    if re.search(r"\b(city|country|countries|state|capital|river|mountain|lake|ocean|sea|island|continent|border|national park|europe|asia|africa|china|russia|town)\b", p):
        return "geography"
    if re.search(r"\b(planet|moon|element|animal|bird|dog|cat|fish|flower|tree|species|science|biology|chemistry|physics|medical|dentist|organ|bone|disease|drug|space)\b", p):
        return "science"
    if re.search(r"\b(sport|nba|nfl|mlb|nhl|fifa|world cup|olympic|soccer|football|tennis|golf|baseball|basketball|athlete|team|player|stadium)\b", p):
        return "sports"
    if re.search(r"\b(war|president|king|queen|emperor|empire|historical|century|ancient|revolution|battle|mythology|god|goddess|history|law|lawyer)\b", p):
        return "history"
    return "words"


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

    written_paths = []
    now_iso = datetime.now(timezone.utc).isoformat()
    for idx, item in enumerate(prompts, start=1):
        pid = (item.get("id") or f"p{idx}").strip()
        text = (item.get("text") or "").strip()
        if not text:
            continue

        raw_map = pop_prompts.get(pid) or {}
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

        tiers = assign_bell_curve_tiers(len(answers))
        for a, t in zip(answers, tiers):
            a["tier"] = t

        pack = guess_pack(text)
        fname = f"krillion-io-{date_str}-{idx:02d}.json"
        fpath = os.path.join(STAGING_DIR, fname)
        payload = {
            "prompt": text,
            "pack": pack,
            "themeId": pack,
            "scope": f"krillion.io {date_str}",
            "flare": "from krillion.io",
            "source": pop_url,
            "sourceAuthoringId": f"krillion-io-{date_str}-{pid}",
            "dayNumber": today.get("dayNumber"),
            "totalDistinct": len(answers),
            "createdAt": now_iso,
            "updatedAt": now_iso,
            "fetchedAt": now_iso,
            "answers": answers,
        }
        with open(fpath, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))
        print(f"  {fname}: {len(answers):,} answers | [{pack}] scope={payload['scope']} | {text}", flush=True)
        written_paths.append(fpath)

    if written_paths and os.path.isfile(os.path.join(ROOT, "scripts", "validate_answer_rarity.py")):
        val = run([sys.executable, os.path.join(ROOT, "scripts", "validate_answer_rarity.py")] + written_paths)
        print(val.stdout.strip())

    dedupe = run([sys.executable, os.path.join(ROOT, "scripts", "dedupe_bank.py"), "--fix"])
    print(dedupe.stdout.strip())

    status = run(["git", "status", "--porcelain", "staging/hourly-vetting", "source/dev/questions/_index.json"]).stdout.strip()
    if not status:
        print(f"No new unique questions for {date_str}.")
        return 0

    run(["git", "add", "staging/hourly-vetting", "source/dev/questions/_index.json"])
    run(["git", "commit", "-m", f"chore(krillion-io): stage {len(written_paths)} questions with bell-curve tiers & real categories ({date_str})"])
    run(["git", "push", "origin", "main"])
    print(f"SUCCESS: Synced {len(written_paths)} krillion.io questions for {date_str}!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
