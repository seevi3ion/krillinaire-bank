"""Auto-compiler for seevi3ion/krillinaire-bank.

Triggered automatically by GitHub Actions whenever `source/schedule.json` or `source/questions/*`
is pushed to `main`. Compiles an immutable `revisions/bank-<N>/` release + updates `latest.json`,
preserving any unchanged questions from the previous revision so ChatGPT only needs to add or
update files in `source/questions/<id>.json` and update `source/schedule.json`!
"""
from __future__ import annotations

import gzip
import hashlib
import json
import re
import sys
import unicodedata
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SOURCE = REPO / "source"
QUESTIONS_DIR = SOURCE / "questions"
SCHEDULE_PATH = SOURCE / "schedule.json"
LATEST_PATH = REPO / "latest.json"

TIER_ORDER = {"plankton": 0, "tooclever": 1, "schooler": 2, "rare": 3, "deepcut": 4, "krillion": 5}
VALID_PACKS = {"cinema", "geography", "science", "sports", "words", "food", "brands", "history", "music", "gaming"}


def normalize(text: str) -> str:
    s = unicodedata.normalize("NFD", str(text).lower())
    s = "".join(ch for ch in s if unicodedata.category(ch) != "Mn")
    s = re.sub(r"['’`]", "", s)
    s = re.sub(r"[^a-z0-9\s]", " ", s)
    s = re.sub(r"\b(the|a|an)\b", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def pack_gzip(out_path: Path, payload) -> dict:
    raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    comp = gzip.compress(raw, compresslevel=9, mtime=0)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(comp)
    return {
        "path": out_path.relative_to(out_path.parents[1]).as_posix(),
        "sha256": hashlib.sha256(comp).hexdigest(),
        "bytes": len(comp),
    }


def tier_counts(n: int) -> dict[str, int]:
    if n < 21:
        raise RuntimeError(f"Question has only {n} unique answers (minimum is 21)")
    krillion_c = min(4, max(1, round(n * 0.003)))
    if n < 50:
        plankton_c = max(1, min(3, round(n * 0.05)))
    elif n < 300:
        plankton_c = max(2, min(7, round(n * 0.025)))
    elif n < 2000:
        plankton_c = max(5, min(18, round(n * 0.01)))
    else:
        plankton_c = max(10, min(50, round(n * 0.003)))
    rem = max(0, n - krillion_c - plankton_c)
    weights = [14, 30, 34, 22]
    mid = [(rem * w) // 100 for w in weights]
    mid[2] += rem - sum(mid)
    counts = [plankton_c, *mid, krillion_c]
    return dict(zip(["plankton", "tooclever", "schooler", "rare", "deepcut", "krillion"], counts))


def read_question_file(qid: str) -> dict | None:
    for ext in (".json", ".json.gz", ".json.bin"):
        p = QUESTIONS_DIR / f"{qid}{ext}"
        if p.is_file():
            raw = p.read_bytes()
            if raw[:2] == b"\x1f\x8b":
                raw = gzip.decompress(raw)
            return json.loads(raw.decode("utf-8"))
    return None


def main() -> int:
    if not SCHEDULE_PATH.is_file():
        print("No source/schedule.json found; skipping.", flush=True)
        return 0

    sched = json.loads(SCHEDULE_PATH.read_text(encoding="utf-8"))
    day = int(sched["day"])
    archives: dict[str, list[str]] = {str(k): list(v) for k, v in sched["archives"].items()}
    daily: list[str] = list(sched["daily"])
    first_endless: list[str] = list(sched["firstEndless"])
    extra_endless: list[str] = list(sched.get("extraEndless") or [])

    if len(daily) < 1:
        raise RuntimeError("daily must have at least 1 ID")

    all_ids = [qid for d in range(1, day) for qid in archives.get(str(d), [])] + daily + first_endless + extra_endless
    expected_total = len(all_ids)
    if len(all_ids) != len(set(all_ids)):
        raise RuntimeError(f"Duplicate prod IDs found for Day {day}: {len(all_ids)} total vs {len(set(all_ids))} unique")

    # Load previous live revision so unchanged questions carry forward seamlessly
    prev_rev = 0
    prev_manifest = None
    prev_rev_dir = None
    prev_by_id: dict[str, dict] = {}
    if LATEST_PATH.is_file():
        prev_ptr = json.loads(LATEST_PATH.read_text(encoding="utf-8"))
        prev_rev = int(prev_ptr["revision"])
        prev_manifest_path = REPO / prev_ptr["manifest"]
        if prev_manifest_path.is_file():
            prev_rev_dir = prev_manifest_path.parent
            prev_manifest = json.loads(prev_manifest_path.read_text(encoding="utf-8"))
            for q in [*prev_manifest.get("questions", []), *prev_manifest.get("archiveQuestions", [])]:
                prev_by_id[q["id"]] = q

    next_rev = prev_rev + 1
    rev_dir = REPO / "revisions" / f"bank-{next_rev}"
    if rev_dir.exists():
        if (rev_dir / "manifest.json").is_file():
            raise RuntimeError(f"Revision directory already exists: {rev_dir}")
        import shutil
        shutil.rmtree(rev_dir)
    rev_dir.mkdir(parents=True, exist_ok=True)

    datasets_meta: dict[str, dict] = {}
    compiled_by_id: dict[str, dict] = {}
    next_creation = max((int(q.get("creationNumber", 0)) for q in prev_by_id.values()), default=0)
    used_creation = {int(q.get("creationNumber", 0)) for q in prev_by_id.values()}
    # Reserve explicit Dev intake numbers even if questions publish in random order.
    reserved_creation: dict[str, int] = {}
    for qid in all_ids:
        if qid in prev_by_id:
            continue
        src = read_question_file(qid)
        if src is None:
            raise RuntimeError(f"Missing source for {qid}")
        num = src.get("creationNumber")
        if type(num) is int:
            if num < 1 or num in used_creation or num in reserved_creation.values():
                raise RuntimeError(f"Conflicting creationNumber {num} for {qid}")
            reserved_creation[qid] = num
    next_creation = max([next_creation, *reserved_creation.values()])
    theme_max: dict[str, int] = {}
    for q in prev_by_id.values():
        t = q["themeId"]
        theme_max[t] = max(theme_max.get(t, 0), int(q.get("themeNumber", 0)))

    for qid in all_ids:
        src = read_question_file(qid)
        if qid in prev_by_id:
            # Preserve already published identities and archive answer content byte-for-byte.
            if prev_manifest is None or prev_rev_dir is None:
                raise RuntimeError(f"Missing previous revision for {qid}")
            old_q = json.loads(json.dumps(prev_by_id[qid]))
            ds_name = old_q["dataset"]
            if ds_name not in datasets_meta:
                old_ds = prev_manifest["datasets"][ds_name]
                dst = rev_dir / old_ds["path"]
                dst.parent.mkdir(parents=True, exist_ok=True)
                dst.write_bytes((prev_rev_dir / old_ds["path"]).read_bytes())
                datasets_meta[ds_name] = dict(old_ds)
            sh_dst = rev_dir / old_q["shard"]["path"]
            sh_dst.parent.mkdir(parents=True, exist_ok=True)
            sh_dst.write_bytes((prev_rev_dir / old_q["shard"]["path"]).read_bytes())
            compiled_by_id[qid] = old_q
            continue

        # Compile only newly promoted questions.
        if src is None:
            raise RuntimeError(f"Missing source/questions/{qid}.json and not found in previous revision")
        raw_answers = src.get("answers") or []
        parsed = []
        for idx, e in enumerate(raw_answers):
            if isinstance(e, str):
                text, aliases, tier, note, score, source_url = e.strip(), [], "deepcut", "", float(len(raw_answers) - idx), "https://www.wikidata.org/"
            else:
                text = str(e.get("text") or e.get("answer") or e.get("canonical") or "").strip()
                aliases = [str(a).strip() for a in (e.get("aliases") or []) if isinstance(a, str) and str(a).strip()]
                tier = str(e.get("tier") or "deepcut").strip().lower().replace(" ", "").replace("_", "")
                if tier not in TIER_ORDER:
                    tier = "deepcut"
                note = str(e.get("note") or "").strip()
                score = float(e.get("score") or (len(raw_answers) - idx))
                source_url = str(e.get("source") or "https://www.wikidata.org/").strip()
                if not source_url.startswith("https://"):
                    source_url = "https://www.wikidata.org/"
            if text:
                parsed.append((TIER_ORDER[tier], idx, text, aliases, tier, note, score, source_url))

        parsed.sort(key=lambda x: (x[0], x[1]))
        deduped = []
        seen_norm: set[str] = set()
        for item in parsed:
            nk = normalize(item[2])
            if not nk or nk in seen_norm:
                continue
            seen_norm.add(nk)
            deduped.append(item)

        n = len(deduped)
        if n < 21:
            raise RuntimeError(f"Question {qid} has only {n} unique canonical answers (minimum 21)")

        alias_claims: dict[str, list[int]] = {}
        rows = []
        krillion_map: dict[str, str] = {}
        tooclever_list: list[int] = []
        for idx, (_, _, text, aliases, tier, note, score, source_url) in enumerate(deduped):
            clean_aliases = []
            for a in aliases:
                na = normalize(a)
                if not na or na == normalize(text) or na in seen_norm:
                    continue
                clean_aliases.append(a)
                alias_claims.setdefault(na, []).append(idx)
            rows.append([f"{qid}-{idx}", text, clean_aliases, source_url, round(score, 4)])
            if tier == "krillion" and len(krillion_map) < 5:
                krillion_map[str(idx)] = note or f"Rare gem: {text}."
            elif tier == "tooclever":
                tooclever_list.append(idx)
        if not krillion_map:
            krillion_map[str(n - 1)] = deduped[-1][5] or f"Rare gem: {deduped[-1][2]}."

        omit_aliases = sorted(na for na, owners in alias_claims.items() if len(set(owners)) > 1)
        alias_owners = {na: owners[0] for na, owners in alias_claims.items() if len(set(owners)) == 1}

        ds_name = re.sub(r"[^a-z0-9-]", "-", qid.lower())[:48]
        ds_ref = pack_gzip(rev_dir / "entities" / f"{ds_name}.json.bin", rows)
        ds_ref["count"] = n
        datasets_meta[ds_name] = ds_ref

        sh_ref = pack_gzip(rev_dir / "questions" / f"{qid}.json.bin", {
            "members": list(range(n)),
            "krillion": krillion_map,
            "tooclever": tooclever_list,
            "omitAliases": omit_aliases,
            "aliasOwners": alias_owners,
        })

        LEGACY_PACK_MAP = {
            "food-brands": "brands", "brands-food": "brands", "food-drink": "food", "food_drink": "food",
            "movies-tv": "cinema", "movies": "cinema", "tv": "cinema", "film": "cinema",
            "music-arts": "music", "arts": "music", "science-nature": "science", "nature": "science",
            "animals": "science", "games": "gaming", "video-games": "gaming", "world": "geography",
            "places": "geography", "general": "words", "everyday": "words", "objects": "words",
        }
        raw_pack = str(src.get("pack") or src.get("themeId") or "words").strip().lower()
        pack = raw_pack if raw_pack in VALID_PACKS else LEGACY_PACK_MAP.get(raw_pack, "words")
        theme_id = re.sub(r"[^a-z-]", "-", str(src.get("themeId") or pack).lower()).strip("-") or pack
        if not re.match(r"^[a-z][a-z-]*$", theme_id):
            theme_id = pack

        if qid in prev_by_id:
            creation_num = int(prev_by_id[qid]["creationNumber"])
            theme_num = int(prev_by_id[qid]["themeNumber"])
            theme_id = prev_by_id[qid]["themeId"]
            history_key = prev_by_id[qid]["historyKey"]
        else:
            if qid in reserved_creation:
                creation_num = reserved_creation[qid]
            else:
                next_creation += 1
                creation_num = next_creation
            theme_max[theme_id] = theme_max.get(theme_id, 0) + 1
            theme_num = theme_max[theme_id]
            history_key = src.get("historyKey") or qid

        compiled_by_id[qid] = {
            "id": qid,
            "historyKey": history_key,
            "creationNumber": creation_num,
            "themeId": theme_id,
            "themeNumber": theme_num,
            "pack": pack,
            "prompt": str(src["prompt"]).strip(),
            "dataset": ds_name,
            "answerCount": n,
            "minimumAnswers": min(n, 21),
            "tierCounts": tier_counts(n),
            "shard": sh_ref,
            "scope": str(src.get("scope") or src["prompt"]).strip(),
            **({"submittedBy": str(src["submittedBy"]).strip()} if src.get("submittedBy") else {}),
            **({"flare": str(src["flare"]).strip()} if src.get("flare") else {}),
            "source": "https://www.wikidata.org/",
        }

    endless_list = [compiled_by_id[qid] for qid in (first_endless + extra_endless)]
    archive_and_daily = [compiled_by_id[qid] for d in range(1, day) for qid in archives[str(d)]] + [compiled_by_id[qid] for qid in daily]

    manifest = {
        "schema": 2,
        "version": 11,
        "edition": "vetted-launch-2026-12-05",
        "revision": next_rev,
        "totalCount": len(endless_list),
        "approvedRelease": {
            "schema": 1,
            "activeRevision": next_rev,
            "approvedCount": len(endless_list) + len(archive_and_daily),
            "expectedCount": expected_total,
        },
        "beta": {
            "day": day,
            "dateKey": sched["dateKey"],
            "dailyId": sched["dailyId"],
            "themesLocked": bool(sched.get("themesLocked", True)),
            "daily": daily,
            "archives": archives,
            "firstEndless": first_endless,
        },
        "dailySchedule": {
            "archives": {**archives, str(day): daily},
        },
        "sourceMetadata": {"autoPublishedFrom": "seevi3ion/krillinaire-bank/source"},
        "datasets": datasets_meta,
        "questions": endless_list,
        "archiveQuestions": archive_and_daily,
    }

    mraw = json.dumps(manifest, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    (rev_dir / "manifest.json").write_bytes(mraw)
    pointer = {
        "schema": 1,
        "revision": next_rev,
        "manifest": f"revisions/bank-{next_rev}/manifest.json",
        "sha256": hashlib.sha256(mraw).hexdigest(),
        "bytes": len(mraw),
    }
    LATEST_PATH.write_text(json.dumps(pointer, indent=2) + "\n", encoding="utf-8")
    print(f"[OK] Auto-published bank-{next_rev} (Day {day}, {expected_total} questions)", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
