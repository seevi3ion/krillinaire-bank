# ChatGPT Handoff — Krillinaire Dev → Prod balanced Daily Dive (updated 2026-12-06)

## Owner correction — high coverage, faster answer verification (2026-12-06)
This replaces the earlier 21-answer fast-track rule. Relax the verification method, NOT answer-bank coverage. Dev contains only substantially researched, promotion-eligible banks. Small samples are research staging only.

### Coverage gate (distinct real identities; aliases count zero)
- Broad/open-ended prompts: minimum 5,000 genuine unique answers. Seek 10,000+ whenever feasible; for very large domains with evidence of abundant available answers (major cities, films, athletes, species, songs, products and similar), use a 10,000 minimum and aim for 20,000–50,000+ where legitimate. Do not stop just because a floor is reached if obvious source coverage remains.
- Naturally limited prompts: a smaller pool is allowed only when the actual prompt domain is demonstrably limited, not because an agent picked a small dataset. Use a recognized census or defensible documented total/estimate for the whole prompt; cover at least 80% of that total and aim for all. For official fixed lists (chemical elements, constellations, etc.) cover 100%. Record evidence, limitations and actual count; if the true domain is large, do not use a limited exception. The 21-answer technical runtime floor is NOT a general admission standard.
- Movie sequels and other broad cinema questions with 50 answers are unfinished. Use systematic licensed film catalog extraction and relationship/category filters; do not accept arbitrary 50–100 samples.
- Record `coverageClass` ("broad", "very-broad", or "limited") in each Dev JSON. Broad requires >=5000, very-broad >=10000. Limited requires `coverageEvidence: {expectedCount, source, reason, fixedList}`, with an integer defensible whole-domain total, source URL, explanation, and boolean fixedList. A catalog subset, unavailable source or time limit is not a limited domain. The promotion job independently filters on real normalized canonical counts and this metadata. Never falsify classification.
- The canceled 22 undersized banks are removed from Dev, but their original authoring research remains intact. Continue expanding those exact approved prompts, particularly movie sequels. Do not readmit until they meet the corrected gate. Keep the two complete official lists.

### Fast answer verification
- Trust documented reputable source catalogs, systematic query/extraction filters and source-level evidence; no compulsory manual search or individual citation lookup for thousands of ordinary answers. Reuse existing agent receipts and automated counts instead of repeating completed research. Audit representative random samples (including familiar, unusual and boundary cases) and the 1–5 Krillion notes; investigate suspicious entries and known systematic errors. If sampling exposes material problems, repair the affected subset or filter, not the entire bank by default.
- Accept reasonable popularity proxies, imperfect alias coverage, minor spelling variants and clearly documented non-exhaustiveness. Remove ambiguous aliases automatically, deduplicate normalized canonical names, and exclude dubious entries without blocking the rest if the resulting count and coverage still qualify. Add useful alternate spellings and official short names without inflating canonical counts. Six nonempty strictly descending rarity tiers and source-backed original notes remain required. Do not require perfect global coverage or player-frequency calibration.
- Preserve source links, licensed-use/attribution evidence, exact prompt and stable authoring identity. Known material reuse restrictions, fabricated answers, systematic semantic errors, normalized cross-answer collisions and duplicate questions remain hard blockers. Use bulk freely reusable sources, not proprietary dumps.
- Prioritize eligible large existing banks, repair and admit them immediately, and use shared datasets to finish multiple prompts. Keep the 20+ admissions/day and 70 balanced ready-bank reserve goals, but do not achieve them with undersized banks. Keep the existing 10/day balanced promotion, archive immutability and date guard unchanged.

The owner superseded strict FIFO release order: finish research independently, enqueue each ready question immediately, and select a randomized, category-balanced Daily Dive from Dev every day.

## Workflow

- Research stays in `seevi3ion/krillion-android` content staging until the exact prompt's intended scope is covered well enough for play. A complete finite list may have fewer than 5,000 answers; a broad bank needs strong, defensible coverage, including obvious answers, not merely a tiny catalog subset. Validate real distinct identities, aliases against runtime normalization, provenance/reuse rights, popularity ordering, six descending rarity populations, and original sourced Krillion notes. Never pad, silently narrow scope, or enqueue unfinished samples.
- Ready questions go in `seevi3ion/krillinaire-bank` main at `source/dev/questions/<id>.json`. A single intake coordinator serializes writes, checks for existing authoring IDs and duplicate prompts in both Dev and Prod, assigns the next unused sequential `creationNumber` and `v11-vetted-NNN-slug` ID, and records source-authoring ID/hash. IDs and intake numbers do not determine the Daily order.
- Daily promotion uses `scripts/daily_selection.py` and `scripts/promote_daily_dev_to_prod.py`. Randomize from the complete eligible Dev pool using a reproducible date seed. Spread picks over as many broad packs as possible, with at most three questions per pack (at least four packs for ten). If five packs have enough questions, choose two each; if six are stocked, distribute across six. If ten balanced questions cannot be selected, skip the day rather than publish an all-one-category or partial Daily Dive.
- The scheduled GitHub Actions job first runs daily at 00:15 UTC (02:15 Israel winter / 03:15 summer) and retries every four hours within that local calendar day if needed, checks the local-date guard, tests the selector, validates the batch, moves exactly ten files to `source/questions/`, archives the previous daily immutably, compiles the next immutable revision, and commits atomically. Adding Dev files alone does not publish. Unselected Dev questions remain available for later draws. An optional legacy queue.json is not a release priority and selected IDs are pruned if present.
- Do not manually edit `source/questions/`, `source/schedule.json`, `revisions/`, or `latest.json`. Preserve all published IDs, archives, Endless assignments and history keys. Do not generate artificial filler or bypass validation to reach ten.

## Required Dev JSON

```json
{
  "id": "v11-vetted-033-example",
  "creationNumber": 33,
  "pack": "geography",
  "themeId": "geography",
  "prompt": "Exact approved prompt.",
  "coverageClass": "broad",
  "scope": "Documented valid scope and limits.",
  "source": "https://example.org/source",
  "sourceAuthoringId": "stable-authoring-id",
  "sourceAuthoringBlob": "git-blob-sha",
  "answers": [
    {"text": "Example", "aliases": [], "tier": "plankton", "source": "https://example.org/source"}
  ]
}
```

Illustrative schema only, not a valid question bank. Meet the scope-dependent coverage gate above (5,000 broad, 10,000 very-broad, evidenced limited exception); provide distinct accepted canonical answers ordered from most familiar to rarest, with source references, aliases, six nonempty descending tier populations, and 1–5 sourced factual Krillion notes. Pack values: cinema, daily, geography, science, words, sports. Use truthful broad classification, not arbitrary pack tags to bypass diversity. Maintain required source attribution/license notices, including any share-alike terms, in the distributed data.

## Research acceleration

Daily owner target (2026-12-06): admit at least 20 newly completed, distinct, fully validated questions to Dev per Israel calendar day; promote exactly 10 in a balanced random Daily Dive. Five research lanes target at least four fully ready questions each per day, with one serialized Dev intake coordinator. Count only actual new commits to Dev, not candidate extractions or reports; a deficit is a blocker to remedy, not permission to pad or bypass validation. Tag new Dev files with `devAdmittedAt` (ISO 8601 with offset), `sourceAuthoringId` and `sourceAuthoringBlob`. Preserve old IDs and use `devAdmittedAt` across Dev and promoted Prod files to calculate daily throughput. The coordinator can reallocate effort and finish bottleneck banks, but must never race with another writer or count semantic duplicates. Prefer completing existing nearly-ready banks, official finite lists, and multiple questions derived from one openly licensed dataset. Keep working after 20 when capacity allows; maintain at least 70 ready questions with balanced pack representation as the operating buffer.

Work across categories in parallel. Prioritize nearly complete banks that can pass the whole question gate now, especially underrepresented packs. Do not wait for a whole agent's assignment or a 100/200-question batch before a ready bank enters Dev. Reusable catalog extraction, popularity signals and automated collision/structural checks should replace manual collection. A large count alone does not establish completion. If a source or license is blocked, record the blocker and move to the next actionable question.
