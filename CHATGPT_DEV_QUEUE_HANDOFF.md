# ChatGPT Handoff — Krillinaire Dev → Prod FIFO Question Queue (Updated 2026-12-06)

## TL;DR — How Your Questions Go Live
1. **Repository:** `https://github.com/seevi3ion/krillinaire-bank` (`main` branch)
2. **Where you put ready questions:** `source/dev/questions/<question-id>.json`
3. **Only add questions that are READY and within the owner's scope** (full answer bank built, vetted, clean aliases, descending popularity order).
4. **FIFO Promotion Rule (10/day):**
   - Every day, `scripts/promote_daily_dev_to_prod.py` pops the **oldest 10 questions** from `source/dev/questions/` in **FIFO order** (First-In, First-Out).
   - Those **10 questions** move from `source/dev/questions/` → `source/questions/` (prod) and become that day's **Daily Dive** (`schedule.json -> daily`).
   - Yesterday's Daily Dive moves immutably into `schedule.json -> archives[prevDay]`.
   - All remaining questions stay safely in `source/dev/questions/` until their day comes.
   - If fewer than 10 dev questions are waiting, promotion skips cleanly (no partial days).

---

## How FIFO Ordering Works (Important!)
`promote_daily_dev_to_prod.py` determines FIFO order in this exact priority:
1. **Optional `source/dev/queue.json`** (if you want explicit order): a JSON array of question IDs, e.g.:
   ```json
   [
     "v11-vetted-031-classic-rock-band",
     "v11-vetted-032-world-river"
   ]
   ```
   Promoted IDs are automatically removed from `queue.json` when they move to prod.
2. **`fifoOrder` or `creationNumber` integer** inside the question JSON (e.g. `"creationNumber": 31`, `"creationNumber": 32`, ...).
3. **Sequential number in the filename** (e.g. `v11-vetted-031-<slug>.json`, `v11-vetted-032-<slug>.json`, ...).

**Recommended practice:** Name every new ready question sequentially starting at `031` (`v11-vetted-031-<slug>.json`, `v11-vetted-032-<slug>.json`, ...) AND set `"creationNumber": 31`, `32`, etc. That guarantees 100% deterministic FIFO order even without `queue.json`.

---

## Required JSON Format for Each File in `source/dev/questions/`
Save each question as `source/dev/questions/<id>.json`:

```json
{
  "id": "v11-vetted-031-world-river",
  "creationNumber": 31,
  "pack": "geography",
  "themeId": "geography",
  "prompt": "Name a river in the world.",
  "scope": "Name a river in the world.",
  "source": "Wikidata / GeoNames / curated scope",
  "answers": [
    { "text": "Nile", "aliases": ["Nile River", "The Nile"] },
    { "text": "Amazon", "aliases": ["Amazon River", "The Amazon"] },
    { "text": "Yangtze", "aliases": ["Chang Jiang"] }
  ]
}
```

### Rules for `answers`:
- Ordered from **most famous / common (index 0 = Plankton)** to **most obscure / rarest (last index = One in a Krillion)**.
- Minimum **21 distinct answers** (aim for the full scope the owner defined so every valid player answer is accepted!).
- Valid `pack` values: `"cinema"`, `"daily"`, `"geography"`, `"science"`, `"words"`, `"sports"`.

---

## What NOT to Touch
- **Do NOT edit `source/questions/`** directly (that is `prod` — managed by the daily 10-question FIFO promoter).
- **Do NOT edit `source/schedule.json`**, `revisions/`, or `latest.json` directly (compiled and published automatically by GitHub Actions).
- **Do NOT add unfinished/out-of-scope drafts** to `source/dev/questions/` — only push a question there once its answers reach the owner's scope and it is ready for prod.

---

## Current Live State (2026-12-06)
- **Live Bank:** `https://seevi3ion.github.io/krillinaire-bank/latest.json` (`revision: 3`)
- **Prod (30 questions):**
  - Day 1 Archive (`v11-vetted-001` .. `v11-vetted-010`)
  - Day 2 Daily Dive (`v11-vetted-011` .. `v11-vetted-020`) — active for `2026-12-06`
  - First Endless (`v11-vetted-021` .. `v11-vetted-030`)
- **Next FIFO ID to create:** `v11-vetted-031-...` in `source/dev/questions/`
