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


def assign_bell_curve_tiers(n: int) -> list[str]:
    """Bell-curve distribution with measly Common (plankton: 10-50 on huge sets, <10 on small sets)."""
    if n <= 0:
        return []
    krillion_c = min(4, max(1, round(n * 0.003)))
    plankton_c = min(max(1, n - krillion_c), compute_common_cap(n))
    rem = max(0, n - krillion_c - plankton_c)
    # Remaining distributed across tooclever, schooler, rare, deepcut
    weights = [14, 30, 34, 22]
    mid_counts = [(rem * w) // 100 for w in weights]
    mid_counts[2] += rem - sum(mid_counts)
    counts = [plankton_c, *mid_counts, krillion_c]
    out: list[str] = []
    for tier, c in zip(TIERS, counts):
        out.extend([tier] * c)
    return out


def guess_pack(prompt: str) -> str:
    # Strictly the 10 Detailed Categories: general, cinema, music, gaming, geography, science, sports, history, words, food-brands
    p = re.sub(r"\([^)]*\)", "", (prompt or "")).lower()
    if re.search(r"\b(video game|game|nintendo|playstation|xbox|pokemon|pokémon|minecraft|fortnite|mario|zelda|esports|steam|rpg|console|arcade)\b", p):
        return "gaming"
    if re.search(r"\b(song|album|band|singer|musician|rapper|instrument|music|spotify|grammy|concert|lyrics|composer|genre|rock|pop|jazz|hip hop)\b", p):
        return "music"
    if re.search(r"\b(movie|film|tv show|series|actor|actress|director|cinema|netflix|disney|anime|cartoon|sitcom|protagonist|character|superhero|oscar|documentary|pixar|marvel)\b", p):
        return "cinema"
    if re.search(r"\b(food|drink|fruit|vegetable|dessert|pizza|burger|snack|candy|chocolate|cheese|bread|coffee|tea|soda|beer|wine|restaurant|fast food|brand|company|logo|car|airline|shoe|clothing|app|store|supermarket|cereal|flavor|sauce|soup|pie|cake|dish|cuisine)\b", p):
        return "food-brands"
    if re.search(r"\b(sport|nba|nfl|mlb|nhl|fifa|world cup|olympic|soccer|football|tennis|golf|baseball|basketball|athlete|team|player|stadium|boxing|ufc|hockey|cricket|rugby)\b", p):
        return "sports"
    if re.search(r"\b(city|country|countries|state|capital|river|mountain|lake|ocean|sea|island|continent|border|national park|europe|asia|africa|china|russia|town|landmark|desert|volcano|bridge)\b", p):
        return "geography"
    if re.search(r"\b(history|historical|war|king|queen|president|empire|ancient|century|battle|dynasty|revolution|monarch|pharaoh|civilization|treaty|explorer|inventor|mythology)\b", p):
        return "history"
    if re.search(r"\b(planet|moon|element|animal|bird|dog|cat|fish|flower|tree|species|science|biology|chemistry|physics|medical|dentist|organ|bone|disease|drug|space|insect|reptile|mammal|weather|dinosaur)\b", p):
        return "science"
    if re.search(r"\b(word|letter|verb|noun|adjective|slang|rhyme|book|novel|poem|author|writer|literature|language|alphabet|idiom|phrase|dictionary|palindrome|vowel|consonant)\b", p):
        return "words"
    return "general"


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
            "needsCategoryReview": True,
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
