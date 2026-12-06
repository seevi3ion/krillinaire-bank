# ChatGPT Handoff — Krillinaire Dev → Prod balanced Daily Dive (updated 2026-12-06)

## Owner update — fast-track Dev admission (2026-12-06)
This section supersedes stricter scope-completeness requirements elsewhere in this document. Dev is a playable staging queue, not a claim of exhaustive research. Admit existing approved, source-backed banks now when they contain at least 21 distinct runtime-normalized real answers, recognizable common answers, valid question identity and pack, six nonempty descending rarity tiers, and 1–5 sourced original Krillion notes. Prefer 50–100+ answers when readily available, but 5,000, worldwide coverage, perfect popularity calibration, full individual source re-audit and completion of an entire agent assignment are NOT admission gates. Record missing coverage and confidence as follow-up work; use `devReviewStatus: "playable-first-pass"` for partial but usable banks. Remove invalid entries and conflicting aliases rather than blocking whole banks; preserve all genuine nonconflicting existing answers where feasible. Use documented source receipts and reasonable factual checks; do not copy prohibited catalog data, invent answers, or ignore known material reuse restrictions. Retain source/attribution metadata and original authoring ID/blob, and avoid exact or semantic duplicate prompts. Prioritize immediate admissions across packs; a single coordinator assigns intake IDs and verifies commits. Do not wait for comprehensive expansion. Keep publisher minimum, integrity checks, balanced selection, date guard, existing archives and production publication limit unchanged. The daily target remains 20+ actual Dev admissions; aim to empty the backlog of eligible banks quickly, then enrich remaining Dev banks before promotion where practical.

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
  "scope": "Documented valid scope and limits.",
  "source": "https://example.org/source",
  "sourceAuthoringId": "stable-authoring-id",
  "sourceAuthoringBlob": "git-blob-sha",
  "answers": [
    {"text": "Example", "aliases": [], "tier": "plankton", "source": "https://example.org/source"}
  ]
}
```

Illustrative schema only, not a valid question bank. Supply at least 21 distinct accepted canonical answers ordered from most familiar to rarest, with source references, aliases, six nonempty descending tier populations, and 1–5 sourced factual Krillion notes. Pack values: cinema, daily, geography, science, words, sports. Use truthful broad classification, not arbitrary pack tags to bypass diversity. Maintain required source attribution/license notices, including any share-alike terms, in the distributed data.

## Research acceleration

Daily owner target (2026-12-06): admit at least 20 newly completed, distinct, fully validated questions to Dev per Israel calendar day; promote exactly 10 in a balanced random Daily Dive. Five research lanes target at least four fully ready questions each per day, with one serialized Dev intake coordinator. Count only actual new commits to Dev, not candidate extractions or reports; a deficit is a blocker to remedy, not permission to pad or bypass validation. Tag new Dev files with `devAdmittedAt` (ISO 8601 with offset), `sourceAuthoringId` and `sourceAuthoringBlob`. Preserve old IDs and use `devAdmittedAt` across Dev and promoted Prod files to calculate daily throughput. The coordinator can reallocate effort and finish bottleneck banks, but must never race with another writer or count semantic duplicates. Prefer completing existing nearly-ready banks, official finite lists, and multiple questions derived from one openly licensed dataset. Keep working after 20 when capacity allows; maintain at least 70 ready questions with balanced pack representation as the operating buffer.

Work across categories in parallel. Prioritize nearly complete banks that can pass the whole question gate now, especially underrepresented packs. Do not wait for a whole agent's assignment or a 100/200-question batch before a ready bank enters Dev. Reusable catalog extraction, popularity signals and automated collision/structural checks should replace manual collection. A large count alone does not establish completion. If a source or license is blocked, record the blocker and move to the next actionable question.
