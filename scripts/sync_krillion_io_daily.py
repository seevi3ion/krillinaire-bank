#!/usr/bin/env python3
"""
Zero-token Daily Sync: Fetches today's prompts from https://krillion.io/api/today,
automatically crawls open Wikipedia Category & List APIs to populate answers for each prompt,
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
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STAGING_DIR = os.path.join(ROOT, "staging", "hourly-vetting")
API_URL = "https://krillion.io/api/today"
WIKI_API = "https://en.wikipedia.org/w/api.php"
WIKI_URL = "https://en.wikipedia.org/wiki/"
UA = "KrillinaireDailySync/1.0 (playvisionstudios@gmail.com)"

STOPWORDS = {
    "name", "a", "an", "the", "of", "in", "on", "at", "to", "for", "with", "that",
    "has", "have", "can", "you", "get", "something", "someone", "from", "by", "or",
    "and", "as", "is", "are", "was", "were", "be", "been", "any", "least", "too",
    "count", "based", "comes", "area", "brand", "procedure", "type", "kind",
}


def norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (text or "").lower()).strip()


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


def wiki_get(params: dict) -> dict:
    params = {**params, "format": "json"}
    url = f"{WIKI_API}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def clean_title(title: str) -> str:
    t = re.sub(r"\s*\([^)]*\)$", "", title).strip()
    if any(t.startswith(pfx) for pfx in ("List of ", "Lists of ", "Category:", "Template:", "Portal:", "Index of ", "Outline of ", "Timeline of ")):
        return ""
    return t


def search_wiki_cats(prompt: str) -> list[str]:
    clean = re.sub(r"^name\s+(an?|the)\s+", "", prompt.strip(), flags=re.I)
    clean = re.sub(r"\([^)]*\)", "", clean).strip(" .?!")
    words = [w for w in re.findall(r"[A-Za-z0-9]+", clean) if w.lower() not in STOPWORDS]
    queries = [clean]
    if len(words) >= 2:
        queries.append(" ".join(words[:4]))
        queries.append(" ".join(words[-3:]))
    cats = []
    seen = set()
    for q in queries[:3]:
        try:
            d = wiki_get({"action": "query", "list": "search", "srsearch": q, "srnamespace": "14", "srlimit": "6"})
            for item in d.get("query", {}).get("search", []):
                t = item.get("title", "")
                if t.startswith("Category:") and t not in seen:
                    seen.add(t)
                    cats.append(t)
        except Exception:
            pass
    return cats[:6]


def search_wiki_lists(prompt: str) -> list[str]:
    clean = re.sub(r"^name\s+(an?|the)\s+", "", prompt.strip(), flags=re.I)
    clean = re.sub(r"\([^)]*\)", "", clean).strip(" .?!")
    pages = []
    seen = set()
    for q in (f"List of {clean}", clean):
        try:
            d = wiki_get({"action": "query", "list": "search", "srsearch": q, "srnamespace": "0", "srlimit": "5"})
            for item in d.get("query", {}).get("search", []):
                t = item.get("title", "")
                if t and t not in seen and ("list of" in t.lower() or len(pages) < 2):
                    seen.add(t)
                    pages.append(t)
        except Exception:
            pass
    return pages[:4]


def fetch_answers_for_prompt(prompt: str, cap: int = 8000) -> list[dict]:
    seen_norm = set()
    answers = []

    def add_item(label: str, src: str):
        t = clean_title(label)
        if not t or len(t) > 90:
            return
        nk = norm(t)
        if nk and nk not in seen_norm:
            seen_norm.add(nk)
            answers.append({"text": t, "aliases": [], "source": src})

    # 1. Crawl matching Wikipedia categories (up to depth 2)
    cats = search_wiki_cats(prompt)
    visited_cats = set()
    queue = [(c, 0) for c in cats]
    while queue and len(answers) < cap:
        cat, depth = queue.pop(0)
        if cat in visited_cats:
            continue
        visited_cats.add(cat)
        cmcontinue = None
        pages_fetched = 0
        while len(answers) < cap and pages_fetched < 12:
            params = {"action": "query", "list": "categorymembers", "cmtitle": cat, "cmlimit": "500"}
            if cmcontinue:
                params["cmcontinue"] = cmcontinue
            try:
                d = wiki_get(params)
            except Exception:
                break
            pages_fetched += 1
            for m in d.get("query", {}).get("categorymembers", []):
                ns = m.get("ns", 0)
                title = m.get("title", "")
                if ns == 0:
                    add_item(title, WIKI_URL + urllib.parse.quote(title.replace(" ", "_")))
                elif ns == 14 and depth < 1 and len(visited_cats) + len(queue) < 24:
                    queue.append((title, depth + 1))
            cmcontinue = d.get("continue", {}).get("cmcontinue")
            if not cmcontinue:
                break

    # 2. Also pull links from top "List of ..." Wikipedia pages if still under cap
    if len(answers) < 200:
        for page in search_wiki_lists(prompt):
            plcontinue = None
            for _ in range(4):
                params = {"action": "query", "titles": page, "prop": "links", "plnamespace": "0", "pllimit": "500"}
                if plcontinue:
                    params["plcontinue"] = plcontinue
                try:
                    d = wiki_get(params)
                except Exception:
                    break
                for pinfo in d.get("query", {}).get("pages", {}).values():
                    for lk in pinfo.get("links", []):
                        title = lk.get("title", "")
                        add_item(title, WIKI_URL + urllib.parse.quote(title.replace(" ", "_")))
                plcontinue = d.get("continue", {}).get("plcontinue")
                if not plcontinue or len(answers) >= cap:
                    break

    return answers


def run(cmd, check=True):
    res = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    if check and res.returncode != 0:
        raise RuntimeError(f"Command failed: {' '.join(cmd)}\n{res.stdout}\n{res.stderr}")
    return res


def main():
    os.makedirs(STAGING_DIR, exist_ok=True)
    run(["git", "pull", "--rebase", "--autostash", "origin", "main"], check=False)

    req = urllib.request.Request(API_URL, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    date_str = data.get("date") or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    prompts = data.get("prompts") or []
    if not prompts:
        print("No prompts returned from krillion.io/api/today.")
        return 0

    def build_one(idx_item):
        idx, item = idx_item
        text = (item.get("text") or "").strip()
        pid = (item.get("id") or f"p{idx}").strip()
        ans = fetch_answers_for_prompt(text)
        return idx, pid, text, ans

    results = []
    with ThreadPoolExecutor(max_workers=4) as ex:
        futs = [ex.submit(build_one, (i, it)) for i, it in enumerate(prompts, start=1)]
        for f in as_completed(futs):
            results.append(f.result())

    results.sort(key=lambda x: x[0])
    for idx, pid, text, ans in results:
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
            "answers": ans,
        }
        with open(fpath, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))
        print(f"  {fname}: {len(ans):,} answers | {text}", flush=True)

    dedupe = run([sys.executable, os.path.join(ROOT, "scripts", "dedupe_bank.py"), "--fix"])
    print(dedupe.stdout.strip())

    status = run(["git", "status", "--porcelain", "staging/hourly-vetting", "source/dev/questions/_index.json"]).stdout.strip()
    if not status:
        print(f"No new unique questions for {date_str}.")
        return 0

    run(["git", "add", "staging/hourly-vetting", "source/dev/questions/_index.json"])
    run(["git", "commit", "-m", f"chore(krillion-io): stage daily questions + answers for {date_str}"])
    run(["git", "push", "origin", "main"])
    print(f"SUCCESS: Synced {len(results)} krillion.io questions with answers for {date_str} and pushed to main.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
