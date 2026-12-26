# Krillinaire — Complete Agent Instructions & Context

> **Read this entire document before making any changes.** This is the single source of truth for any AI agent (ChatGPT, Codex, Gemini, etc.) working on **Krillinaire: Daily Trivia Dive**.

---

## 1. Project Overview
- **Game:** **Krillinaire: Daily Trivia Dive** (`com.seevi3ion.krillinaire`, studio **PlayvisionStudios**)
- **Genre:** Ocean-diving reverse-popularity trivia game (players try to name obscure valid answers to dive deeper into the ocean).
- **Business Model & Hard Constraints:**
  - **100% Free-to-Play, Ad-Funded ONLY.**
  - **ZERO In-App Purchases (IAP).**
  - **ZERO Paid Infrastructure** (no Firebase Blaze, no paid APIs; uses GitHub Pages / Raw GitHub + free Firebase Spark RTDB).
- **Repositories:**
  1. **Content & Skins Bank (this repo):** `seevi3ion/krillinaire-bank` (branch: `main`, GitHub Pages: `https://seevi3ion.github.io/krillinaire-bank/`)
  2. **Android / Web App:** `seevi3ion/krillion-android` (active development branch: `codex/beta-dives-gemini-handoff`)
  3. **Private Owner Admin Board:** `admin/krillinaire-admin.html` in `krillion-android`, published as a private draft release (`untagged-b2a9b8a54f53466c8a9f`).

---

## 2. Repository Structure (`seevi3ion/krillinaire-bank`)

| Path | Purpose |
|---|---|
| `staging/unapproved_ideas.json` | Unapproved question ideas (`approved: false`). When the owner approves an idea in the Admin Board, it is removed here and created as a `0`-answer file in `staging/hourly-vetting/`. |
| `staging/hourly-vetting/*.json` | **Two stages live here based on answer count:**<br>• **Staging (`0` answers):** Waiting for the AI agent to populate.<br>• **Checking (`>= 1` answers):** Populated by the AI agent (or imported from `krillion.io`), waiting for owner review → `PUSH TO DEV` or `REMAKE (0 ANS)`. |
| `staging/hourly-vetting/_index.json` | Parsed index for the Admin Board (`file`, `num`, `pack`, `prompt`, `totalDistinct`, `flare`, `limitedScopeAtLimit`). |
| `staging/question_notes.json` | Owner notes keyed by question prompt (`{ "Name a ...": "note text" }`). Always read this before populating a question! |
| `source/dev/questions/*.json` | **Dev Queue** — owner-vetted questions ready to be promoted to Prod. |
| `source/dev/questions/_index.json` | Parsed index for Dev Queue (`file`, `id`, `pack`, `prompt`, `totalDistinct`, `flare`, `limitedScopeAtLimit`, `doubleChecked`). |
| `source/questions/*.json` | **Prod** — newly promoted Prod questions. |
| `source/schedule.json` | **Prod Daily Dive** schedule (`daily`: array of question IDs currently in Today's Daily Dive). |
| `revisions/bank-*/manifest.json` & `latest.json` | Published live Prod manifest & revision pointer. |
| `skins/dev/*.png` | Dev skins (filename format: `<slug>__<rarity>__<price>.png`). Every newly uploaded skin starts in Dev. |
| `skins/prod/*.png` & `skins/catalog_prod.json` | Live Prod Trench Store skins & catalog. |
| `status/changelog.json` | **User-facing changelog** (ONLY for Prod skin updates when owner confirms notify; **NEVER** write question changes here). |
| `status/agent_changelog.json` | **Agent activity log** displayed on the Admin Board Home page. |
| `scripts/dedupe_bank.py` | Deduplicates staged/dev questions and rebuilds both `_index.json` files while preserving `flare` and `limitedScopeAtLimit`. |
| `scripts/sync_krillion_io_daily.py` | Zero-token daily script fetching `krillion.io` daily questions + answer popularity, tagging `"flare": "from krillion.io"`. |

---

## 3. Question Pipeline Rules (CRITICAL)

### Stage Flow
`Ideas` → `Staging (0 answers)` → `Checking (1+ answers)` → `Dev` → `Prod`

### What the AI Agent MUST Do Every Run (Editable via Admin Page)
1. **Active Run Workload (At Least 7 Questions + 7 Checking → Dev + 7 Ideas → Staging + 10 New Ideas + Error & Push Audit):**
   - Always `git pull --rebase origin main` first so you read the latest `AGENT_INSTRUCTIONS.md` and bank state.
   - **Audit & Self-Heal Daily Push / Scripts FIRST (CRITICAL):**
     - Check `status/scripts_log.json`, `source/schedule.json`, and `latest.json`. Questions **MUST** push to Prod daily without fail!
     - If any script failed, stalled, or missed today's Daily Dive push, **diagnose and fix the script/error on the spot**, re-run it, and verify `latest.json` is live.
   - **Review User Errors:**
     - Fetch `https://hip-fusion-516616-f3-default-rtdb.firebaseio.com/reports.json` and review any open player error reports. Include a concise bullet summary of all open user errors in your final report to the owner.
   - **Populate / Expand AT LEAST 7 Questions:**
     - You **MUST complete at least 7 questions** every run. If you skip a question (e.g., broken/unverifiable/duplicate), immediately pick another from Staging or Checking so you still complete **at least 7 full questions**.
     - First pick `0`-answer questions from **Staging** (`staging/hourly-vetting/` with `0` answers).
     - If Staging has fewer than 7, fill remaining slots from **Checking** (`staging/hourly-vetting/` with `>= 1` answers, NOT marked `"limitedScopeAtLimit": true`), sorted from least to most answers.
     - Process sequentially, finishing each question thoroughly before moving to the next.
   - **Promote 7 Checking → Dev (After Ratio & Quality Check):**
     - Verify clean scope, `validate_answer_rarity.py` (`missingTier=0`, `invalidTier=0`), and correct measly Common/`plankton` ratio (`<= 50` max on huge sets, `<10` on small sets). Move up to 7 verified Checking questions into `source/dev/questions/` with `"doubleChecked": true`.
   - **Promote 7 Unique & Good Ideas → Staging + Propose 10 New Ideas:**
     - Move up to 7 unique, globally fun ideas from `staging/unapproved_ideas.json` into `staging/hourly-vetting/` (`0` answers), and append 10 fresh deduplicated ideas (`"approved": false`) to `staging/unapproved_ideas.json`.
   - **End-of-Run Concise Owner Report:** Always output a crisp, concise summary covering: (1) Bank state (Staging / Checking / Dev / Prod Day #), (2) The 7+ questions completed & promoted, (3) Open user errors from `/reports.json`, and (4) Any script/push errors detected and fixed.
2. **Read Owner Notes:** Check `staging/question_notes.json` for any note matching the question's `prompt` and follow its guidance.
3. **Focused Scope Discipline & STRICT ANTI-GIBBERISH RULE (CRITICAL):**
   - **NEVER generate gibberish, nonsensical, contrived, awkwardly phrased, or AI-slop questions or answers!** Every question prompt MUST read like crisp, natural, unmistakable, fun trivia English that a real human player immediately understands in 2 seconds (e.g., *"Name a Pixar movie"*, *"Name a chess opening"*, *"Name a capital city in Europe"*).
   - **NEVER generate gibberish, typo-ridden, made-up, or irrelevant answers.** Every single answer must be a genuine, verifiable, correctly spelled real-world entity matching the prompt's exact scope.
   - **Do NOT choose or expand into overly broad, vague scopes** (e.g., "Name a thing in a house" or "Name a person"), because overly broad scopes cause hallucinations, junk entries, and unrelated answers!
   - Prefer crisp, concrete, verifiable real-world categories with clear boundaries (hundreds to a few thousand genuine, factual entries).
   - **Fill the true scope accurately, NEVER pad with unrelated or hallucinated answers.**
   - If a question has a genuinely **limited scope** (e.g., countries in Africa, chemical elements, NBA teams), fill its true scope completely and set `"limitedScopeAtLimit": true`.
4. **Preserve Flairs Across All Stages:**
   - NEVER strip `"flare"` (e.g. `"from krillion.io"`, `"user submitted"`, `"remake (0 ans)"`) or `"limitedScopeAtLimit"` when updating or moving a question file or rebuilding `_index.json`.
5. **Global Player Familiarity & MEASLY Common (`plankton`) Rule (CRITICAL):**
   - **Evaluate the Question Globally First:** Before assigning rarities, evaluate how likely a **regular person from anywhere in the world** is to know an answer, and rank answers by real global popularity (Wikipedia pageviews/article prominence or `krillion.io` popularity — **NEVER alphabetical**).
   - **Keep Niche Questions Very Rare:** Avoid niche prompts where regular global players barely know 1–2 answers.
   - **Common (`plankton`) MUST Be a Measly Sliver — Barely More Than `1-in-a-krillion`!**
     - `plankton` (Common) is reserved **ONLY for actual super-common household knowledge** that virtually everybody on Earth immediately blurts out first!
     - **Common (`plankton`) MUST ALWAYS BE WAY LESS THAN 100 ANSWERS** — even on massive 10,000+ answer questions:
       - **Tiny Scope (`< 50` ans):** `plankton` = **`1 – 3` answers** (~3–5%), `krillion` = `1` answer.
       - **Small Scope (`50 – 300` ans):** `plankton` = **`2 – 7` answers** (~1.5–2.5%), `krillion` = `1 – 2` answers.
       - **Medium Scope (`300 – 2,000` ans):** `plankton` = **`5 – 18` answers** (~0.8–1.5%), `krillion` = `2 – 3` answers.
       - **Large / Massive Scope (`2,000+` / tens of thousands of ans):** `plankton` = **`10 – 50` answers MAX** (**HARD CAP 50 — NEVER 100+!**), `krillion` = `3 – 4` answers.
     - Distribute all remaining answers across `tooclever` (~14%), `schooler` (~30%), `rare` (~34%), and `deepcut` (~22%).
   - **Persisted Tier Gate:** Every single answer object MUST have its own persisted lowercase `"tier"` (`plankton`, `tooclever`, `schooler`, `rare`, `deepcut`, `krillion`) and pass `python scripts/validate_answer_rarity.py <file>` (`missingTier=0`, `invalidTier=0`) before committing. Ensure JSON format matches the Admin Board schema (`prompt`, `pack` — NEVER `"daily"`, `scope`, `totalDistinct`, `answers`).
6. **Persisted Rarity Is Mandatory Before Completion:**

### REQUIRED PER-ANSWER RARITY — COMPLETION GATE
- Before working, read the complete current AGENT_INSTRUCTIONS.md in seevi3ion/krillinaire-bank on main.
- Every answer in each populated question you create or expand MUST be an object with its own persisted "tier" field. Use exactly one lowercase value: plankton, tooclever, schooler, rare, deepcut, krillion.
- Display labels such as Common/Rare, a question-level tier, a "rarity" key, bare answer strings, null/empty tiers, "unassigned", and a UI-only fallback do NOT satisfy this requirement.
- Example answer shape: {"text":"A real answer","aliases":[],"source":"https://example.org/source","tier":"plankton"}. Replace the example with a real sourced answer; preserve all other answer metadata.
- Rank canonical answers by defensible global familiarity or real player-popularity evidence BEFORE applying the scope-dependent probability-curve targets in AGENT_INSTRUCTIONS.md. Familiar answers go toward plankton; obscure answers toward deepcut/krillion. Never assign tiers alphabetically, randomly, by hash, or solely by original file order. Do not fabricate popularity measurements.
- Preserve existing valid tiers unless the owner explicitly requests recalibration. Assign defensible tiers to every newly added answer AND every previously missing/invalid tier in a question you touch; leave unrelated questions alone.
- Preserve text, aliases, source, IDs, score, note, flare, doubleChecked, and limitedScopeAtLimit while adding tier fields. Never add or delete answers to manufacture a rarity distribution.
- Before reporting completion, run: python scripts/validate_answer_rarity.py <each completed staging/hourly-vetting/question.json>. Validate the full saved arrays, not a sample. Run it again after deduplication/index rebuilding for every surviving completed question.
- The validator must exit 0 with missingTier=0 and invalidTier=0. A failed validation means unfinished work: repair the actual saved data before committing a completed question. Do not defer rarity assignment to Dev promotion or hide Unassigned in the admin.
- Report each completed question's answer count and counts for all six tiers, plus the validation result. Untouched zero-answer drafts and unapproved ideas may remain empty but must never be claimed as completed questions.

7. **Deduplicate & Rebuild Indexes:**
   - After modifying files, run `python scripts/dedupe_bank.py --fix` so no duplicate questions exist and both `_index.json` files are up to date.
8. **Log Your Work:**
   - Prepend a run entry to `status/agent_changelog.json` (`timestamp`, `processed`, `autoPushedDev`, `stagedNew`, `items`: `[{ prompt, pack, before, after, status }]`).
   - **NEVER** write question changes to `status/changelog.json` and **NEVER** trigger user notifications for question changes.

---

## 4. Skins Pipeline Rules
- **Fixed Rarity Pricing:**
  - `starter`: `0` Pearls
  - `common`: `120` Pearls
  - `rare`: `300` Pearls
  - `epic`: `550` Pearls
  - `legendary`: `900` Pearls
  - `krillion`: `1500` Pearls
- **Dev First:** Every newly added skin goes to `skins/dev/` first. Skins only move to `skins/prod/` and `skins/catalog_prod.json` when the owner manually promotes them.
- **GitHub Contents API `PUT` Rule:** Whenever uploading/promoting a file via GitHub Contents API (`PUT /repos/seevi3ion/krillinaire-bank/contents/...`), **always check if the file already exists and pass its `sha`** to avoid `HTTP 422 ("sha" wasn't supplied)`.
- **Refunds & Notifications:** Removing a Prod skin automatically refunds Pearls to players who owned it. Prod skin changes can optionally notify users via `status/changelog.json` (`notify: true/false`).

---

## 5. Admin Board & Error Diagnostics
- The Private Admin Board (`admin/krillinaire-admin.html`) has a **Verbose Error Logs** page (`🐛` button in the top-right header) that captures all JS errors, unhandled promises, `console.error`/`console.warn`, and failed HTTP/GitHub API calls with status codes and response snippets.
- When the user pastes an `=== KRILLINAIRE ADMIN BOARD ERROR REPORT ===`, diagnose the exact HTTP status / stack trace, fix the root cause, and re-upload `admin/krillinaire-admin.html` to the private draft release:
  ```bash
  gh release upload untagged-b2a9b8a54f53466c8a9f admin/krillinaire-admin.html --clobber --repo seevi3ion/krillion-android
  ```
