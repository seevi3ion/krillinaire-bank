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

### What the AI Agent MUST Do
1. **ONLY work on `0`-answer questions in `staging/hourly-vetting/` (Staging).**
   - Never touch questions that already have `>= 1` answers (those are in **Checking** for the owner).
   - Never touch `source/questions/`, `source/schedule.json`, or `revisions/` (**Prod is owner-only**).
   - Process up to **20 questions per run**, sequentially, finishing each question completely before moving to the next.
   - As soon as you write answers (`>= 1`) into a Staging file, it automatically moves to **Checking** in the Admin Board.
2. **Read Owner Notes:** Check `staging/question_notes.json` for any note matching the question's `prompt` and follow its guidance.
3. **Strict Scope Discipline (Quality > Quantity):**
   - Research the true real-world scope of the question ("how many X exist?").
   - **Fill the true scope, NEVER go over it with unrelated/bullshit answers.** A clean question with 40 accurate answers is far better than 2,000 polluted answers.
   - If the question has a naturally limited scope and you reached its limit, set `"limitedScopeAtLimit": true`.
4. **Preserve Flairs Across All Stages:**
   - NEVER strip `"flare"` (e.g. `"from krillion.io"`, `"user submitted"`, `"remake (0 ans)"`) or `"limitedScopeAtLimit"` when updating or moving a question file or rebuilding `_index.json`.
5. **Popularity Ranking (NEVER Alphabetical):**
   - Rank answers from **most famous/obvious → most obscure** using real popularity signals (e.g., Wikipedia article byte length / pageviews, or `krillion.io` player popularity). Never assign rarities by A–Z order.
6. **Forgiving Probability-Curve Rarity Distribution:**
   - Tiers (most common → rarest): `plankton`, `tooclever`, `schooler`, `rare`, `deepcut`, `krillion`.
   - Target curve:
     - `plankton` (Common): ~12% (only the most obvious/simple answers)
     - `tooclever`: ~22%
     - `schooler` (curve peak): ~28%
     - `rare`: ~24%
     - `deepcut`: ~14%
     - `krillion` (1-in-a-Krillion): **strictly 1 to 4 answers total**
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
