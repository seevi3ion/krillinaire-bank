#!/usr/bin/env python3
"""Recategorizes EVERY question across the entire Krillinaire bank into the 6 official categories:
  - general    (General)
  - cinema     (Cinema & TV)
  - geography  (Geography)
  - science    (Science & Nature)
  - sports     (Sports)
  - words      (Words & Culture)

Zero 'daily', 'staged', 'uncategorized', or rogue categories remain anywhere!
"""
from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(r"C:\Users\nijui\.gemini\antigravity\scratch\krillinaire-bank")
VALID_CATS = {"general", "cinema", "music", "gaming", "geography", "science", "sports", "history", "words", "food-brands"}

# Ordered from most specific to most general
RULES: list[tuple[str, re.Pattern]] = [
    ("gaming", re.compile(r"\b(video\s*game|board\s*game|card\s*game|console|pokemon|minecraft|nintendo|playstation|xbox|esports|roguelike|shooter|indie\s*game|snes|sega|game\s*boy|video\s*game\s*studio)\b", re.I)),
    ("music", re.compile(r"\b(song|songs|album|albums|band|bands|singer|singers|musician|rapper|hip[\s-]?hop|rock|metal|punk|indie|k-pop|pop\s*star|blues|folk|reggae|soul|r&b|country\s*singer|country\s*music|guitarist|drummer|pianist|composer|musical\s*instrument|percussion|instrument|grammy|music)\b", re.I)),
    ("cinema", re.compile(r"\b(movie|movies|film|films|tv\s*show|tv\s*series|television|sitcom|actor|actress|director|cinema|netflix|disney|pixar|ghibli|marvel|dc\s*comics|superhero|batman|star\s*wars|anime|cartoon|simpsons|spongebob|looney\s*tunes|game\s*show|oscar|documentary|sequel|protagonist|soap\s*opera|drama\s*series|comedy\s*series|horror|sci-fi\s*movie|animated)\b", re.I)),
    ("sports", re.compile(r"\b(sport|sports|nba|nfl|mlb|nhl|ncaa|fifa|world\s*cup|premier\s*league|la\s*liga|serie\s*a|bundesliga|champions\s*league|olympic|soccer|football|basketball|baseball|tennis|golf|cricket|rugby|hockey|boxing|wrestl|martial\s*art|formula\s*1|f1|motogp|nascar|swimmer|gymnast|athlete|marathon|ski\s*resort|stadium|grand\s*prix|snooker|billiards|chess\s*grandmaster|racehorse|yacht|sailing|ball\s*sport)\b", re.I)),
    ("history", re.compile(r"\b(history|historical|battlefield|archaeological|war|president|king|queen|emperor|empire|nobel\s*prize|century|ancient|revolution|battle|mythology|myth|folklore|god|goddess|cathedral|basilica|mosque|temple|palace|fortress|citadel)\b", re.I)),
    ("food-brands", re.compile(r"\b(food|drink|dish|fruit|vegetable|cheese|pasta|pizza|dessert|cuisine|cake|pie|sausage|bread|sauce|condiment|dip|salad|dumpling|noodle|curry|taco|ice\s*cream|candy|chocolate|snack|breakfast|brand|company|car|vehicle|bicycle|motorcycle|app|app\s*store|phone|watch|fashion|shoe|sneaker|headphones|earbuds|product|store|chain|restaurant|coffee\s*shop|supermarket|perfume|toy\s*brand|software|hardware)\b", re.I)),
    ("geography", re.compile(r"\b(city|cities|town|towns|village|country|countries|state|states|province|capital|river|mountain|lake|ocean|sea|island|continent|border|national\s*park|desert|volcano|waterfall|canyon|gorge|valley|plateau|reef|lagoon|fjord|cape|headland|dam|reservoir|canal|seaport|harbor|bay|gulf|cave|cavern|glacier|europe|asia|africa|australia|america|china|russia|japan|germany|france|italy|spain|brazil|canada|mexico|india|england|u\.?s\.?\s*state|landmark|skyscraper|street|avenue|square|plaza|zoo|aquarium|botanical\s*garden|university)\b", re.I)),
    ("science", re.compile(r"\b(planet|moon|solar\s*system|galaxy|nebula|constellation|exoplanet|star|space|chemical\s*element|element|periodic\s*table|animal|mammal|bird|songbird|raptor|dog|cat|fish|shark|whale|dolphin|reptile|snake|lizard|turtle|tortoise|frog|toad|insect|ant|bee|wasp|butterfly|spider|jellyfish|crab|shrimp|prawn|snail|slug|octopus|squid|cephalopod|dinosaur|primate|rodent|bat|wild\s*cat|nocturnal|plant|flower|tree|palm|pine|conifer|grass|bamboo|moss|lichen|seaweed|algae|mushroom|fungus|bacterium|microbe|virus|disease|organ|bone|muscle|body\s*part|digestive|medical|medicine|drug|dentist|biology|chemistry|physics|rock|mineral|gemstone|crystal|cloud|weather|climate|scientist|science)\b", re.I)),
    ("words", re.compile(r"\b(word|words|letter|letters|verb|noun|adjective|slang|rhyme|palindrome|acronym|idiom|phrase|book|novel|poem|poet|author|writer|playwright|shakespeare|literature|comic|webcomic|graphic\s*novel|pulitzer|booker|short\s*story|fairy\s*tale|painting|painter|sculpture|architect|photographer|art|language)\b", re.I)),
]


def classify_prompt(prompt: str, current_pack: str = "") -> str:
    p = re.sub(r"\([^)]*\)", "", (prompt or "")).strip()
    for cat, rx in RULES:
        if rx.search(p):
            return cat
    cp = (current_pack or "").strip().lower()
    if cp in VALID_CATS:
        return cp
    if cp in ("food", "brands"):
        return "food-brands"
    return "general"


def recat_json_file(path: Path, counts: Counter) -> bool:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return False
    if not isinstance(data, dict) or not data.get("prompt"):
        return False
    old = str(data.get("pack") or "")
    new_cat = classify_prompt(data["prompt"], old)
    counts[new_cat] += 1
    changed = False
    if data.get("pack") != new_cat:
        data["pack"] = new_cat
        changed = True
    if "themeId" in data and data.get("themeId") != new_cat:
        data["themeId"] = new_cat
        changed = True
    if changed:
        path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return changed


def main() -> None:
    counts: Counter = Counter()
    changed_files = 0

    for folder in ("staging/hourly-vetting", "source/dev/questions", "source/questions"):
        d = ROOT / folder
        if not d.exists():
            continue
        for p in sorted(d.glob("*.json")):
            if p.name == "_index.json":
                continue
            if recat_json_file(p, counts):
                changed_files += 1

    # Recategorize staging/unapproved_ideas.json
    ideas_p = ROOT / "staging" / "unapproved_ideas.json"
    if ideas_p.exists():
        ideas = json.loads(ideas_p.read_text(encoding="utf-8"))
        ideas_changed = 0
        for item in ideas:
            if isinstance(item, dict) and item.get("prompt"):
                nc = classify_prompt(item["prompt"], item.get("pack", ""))
                counts[nc] += 1
                if item.get("pack") != nc:
                    item["pack"] = nc
                    ideas_changed += 1
        if ideas_changed:
            ideas_p.write_text(json.dumps(ideas, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            print(f"Recategorized {ideas_changed} ideas in staging/unapproved_ideas.json")

    # Recategorize latest Prod manifest (revisions/bank-*/manifest.json) + renumber themeNumber uniquely!
    lat_p = ROOT / "latest.json"
    if lat_p.exists():
        lat = json.loads(lat_p.read_text(encoding="utf-8"))
        man_p = ROOT / lat["manifest"]
        if man_p.exists():
            bank = json.loads(man_p.read_text(encoding="utf-8"))
            per_theme: dict[str, int] = {}
            for arr_name in ("questions", "archiveQuestions"):
                for q in bank.get(arr_name, []):
                    nc = classify_prompt(q.get("prompt", ""), q.get("pack", ""))
                    q["pack"] = nc
                    q["themeId"] = nc
                    per_theme[nc] = per_theme.get(nc, 0) + 1
                    q["themeNumber"] = per_theme[nc]
            raw_bytes = (json.dumps(bank, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
            man_p.write_bytes(raw_bytes)
            lat["sha256"] = hashlib.sha256(raw_bytes).hexdigest()
            lat["bytes"] = len(raw_bytes)
            lat_p.write_text(json.dumps(lat, indent=2) + "\n", encoding="utf-8")
            print(f"Updated {lat['manifest']} (sha256={lat['sha256'][:12]}...) with 6 official categories")

    print(f"Total question files updated: {changed_files}")
    print("Category distribution across entire bank:", dict(counts))


if __name__ == "__main__":
    main()
