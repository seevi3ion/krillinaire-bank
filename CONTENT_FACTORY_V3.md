# Krillinaire content factory v3 — 20+ Dev / 10 Prod per day

Owner instruction: December 6, 2026. Supersedes prior agent-specific original-ten gate, old 100/200 batch completion gates, strict FIFO release order, and old scheduled research assignments. No existing published content changes.

## Output
- At least 20 distinct genuinely completed questions newly admitted into Dev per Asia/Jerusalem calendar date, not merely researched. Five independent research lanes each target at least four fully ready banks/day; intake may exceed 20.
- Exactly ten ready Dev questions become the day's Daily Dive, selected by the existing randomized balanced selector; maximum three per pack, at least four packs. If impossible, retry later on that same date. Never fill with incomplete banks.
- Maintain a 70-question balanced Dev buffer. The one intake coordinator measures real admissions, available balanced capacity (sum of min(pack_count,3)), actual production schedule, and deficits. No promises of completion unsupported by commits.

## Five research lanes (disjoint authoring ownership)
Repository seevi3ion/krillion-android. Use the canonical exact approved manifests on main, content/expansion-100 and content/expansion-101-200. Preserve their original IDs and wording. The separate content/expansion-200 branch contains a newer 200-prompt manifest and candidate data. Its prompts must be screened against BOTH approved manifests and Prod/Dev: prefer the approved version of overlapping prompts (e.g. country-city questions); use candidate data as evidence, not separate question credit. Newer prompts may be staged if genuinely distinct, defensible and within owner scope.

| Lane | Approved agent numbers (both main batches) | Separate expansion-200 manifest numbers | Typical runtime pack |
|---|---|---|---|
| Geography | 1 | 001–060 | geography |
| Cinema and gaming | 3, 6 | 101–140 | cinema |
| Sports | 7 | 081–100 | sports |
| Science and technology | 2, 8, 10 | 181–200 | science / words as appropriate |
| Music, food and culture | 4, 5, 9 | 061–080, 141–180 | words / cinema as appropriate |

Classification must be truthful; do not relabel to bypass diversity. Continue authoring in each bank's existing folder and branch. Only the intake coordinator may write to krillinaire-bank. Avoid cross-lane writes. Read each existing assignment/progress record for schema and source constraints but disregard outdated ordering gates. Reuse actual existing content. Do not make agents repeat completed work.

## Execution per research run
1. Read GitHub live manifest/progress and select the closest actionable bank(s), prioritizing existing nearly-ready work and efficient shared licensed data sources. Do not stop at status reporting. Aim to finish multiple banks if feasible; perform source extraction, validation, and commits.
2. Reasonably cover the exact intended scope: finite categories need full defensible sets; broad categories need substantial representative coverage including all obvious answers, not worldwide literal exhaustiveness. Do not narrow silently or inflate with aliases. Target thousands where feasible; no arbitrary quota overrides truth.
3. Verify source provenance and commercial reuse rights, required attribution/share-alike, complete shard paths/counts/hashes, distinct identity and source IDs, canonical and aliases with runtime normalization, familiar answers, popularity proxy ordering, six strictly descending nonempty tiers, 1–5 original sourced Krillion notes. Mark real coverage limits. If blocked, move to another actionable bank and preserve evidence; never pass a draft.
4. Commit actual files and update the assigned progress/metadata with evidence. Mark a bank ready for intake only when the question-level gate passes; report ready IDs and commit links. Use pinned source snapshots, automated checks and non-force updates. If all assigned approved banks are genuinely exhausted, develop additional clearly distinct prompts within that lane, separately staged and screened against all manifests; do not invent answers.
5. Do not edit prod, schedules, archives, app runtime, releases or build artifacts.

## Intake coordinator
Read the handoff and latest CDN schedule/manifest/Dev and Prod file lists; inspect real banks across all five lanes every run. Prioritize missing packs and near-complete banks. Independently verify actual full entries (including shards), counts, alias and canonical collision checks under compiler normalization, source/licensing/attribution, familiarity ordering and Krillion notes. Reject unresolved defects. When possible, repair a candidate in its authoring area with actual evidence, coordinating against its current branch head. Write actual complete plain JSON into Dev immediately; do not wait for a whole batch or separate approval. Preserve exact prompt, source-authoring ID/blob, source references/attribution and answer tier/source/note fields, assign next unused sequential intake ID/creationNumber under a single writer, and set devAdmittedAt. Avoid exact and semantic duplicate questions, including the previously approved overlap between branches. Use non-force updates and verify commit/readback. Measure admissions on the local calendar day from timestamps across Dev and promoted source/questions. Include count and packs of ready inventory, balanced capacity, actual release status, admissions versus 20, and actionable blockers. Do not claim a question entered Dev without a verified CDN commit. Check GitHub Actions for failed promotion; no manual schedule/revision edits, no extra production releases, and no draft promotion. The existing GitHub Actions publisher retries automatically.
