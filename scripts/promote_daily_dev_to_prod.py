"""Promote 10 vetted Dev questions per day using randomized pack-balanced selection.
Creation numbers remain immutable intake identifiers, not release ordering.
Previous Daily Dives and all published questions remain immutable.
If the pool cannot supply a full balanced batch, skip without moving anything.
"""
from __future__ import annotations

import datetime
import json
import gzip
import shutil
import subprocess
import sys
from pathlib import Path
from zoneinfo import ZoneInfo

from auto_publish_from_source import normalize, VALID_PACKS
from daily_selection import DAILY_BATCH_SIZE, MAX_PER_PACK, select_daily
from dev_coverage import coverage_error

REPO = Path(__file__).resolve().parents[1]
DEV_DIR = REPO / "source" / "dev" / "questions"
QUEUE_PATH = REPO / "source" / "dev" / "queue.json"
PROD_DIR = REPO / "source" / "questions"
SCHEDULE_PATH = REPO / "source" / "schedule.json"


def file_to_qid(p: Path) -> str:
    name = p.name
    for suf in (".json.gz", ".json.bin", ".json"):
        if name.endswith(suf):
            return name[: -len(suf)]
    return p.stem


def main() -> int:
    DEV_DIR.mkdir(parents=True, exist_ok=True)
    PROD_DIR.mkdir(parents=True, exist_ok=True)
    sched = json.loads(SCHEDULE_PATH.read_text(encoding="utf-8"))

    today = datetime.datetime.now(ZoneInfo("Asia/Jerusalem")).date()
    prev_date = datetime.date.fromisoformat(sched["dateKey"])
    if prev_date >= today:
        print(f"Daily Dive already published for {prev_date}; no second promotion today.", flush=True)
        return 0

    queue_list: list[str] = []
    if QUEUE_PATH.is_file():
        try:
            raw = json.loads(QUEUE_PATH.read_text(encoding="utf-8"))
            if isinstance(raw, list):
                queue_list = [str(x) for x in raw]
        except Exception:
            queue_list = []

    dev_files = sorted(
        [
            p
            for p in DEV_DIR.iterdir()
            if p.is_file()
            and (p.name.endswith(".json") or p.name.endswith(".json.gz") or p.name.endswith(".json.bin"))
        ],
        key=lambda p: p.name,
    )

    if len(dev_files) < DAILY_BATCH_SIZE:
        print(
            f"Only {len(dev_files)} dev questions waiting (need {DAILY_BATCH_SIZE} for daily promotion). Skipping promotion.",
            flush=True,
        )
        return 0

    published_ids = set(sched["daily"] + sched["firstEndless"] + sched.get("extraEndless", []))
    for archived_ids in sched.get("archives", {}).values():
        published_ids.update(archived_ids)

    PACK_ALIASES = {"food-brands": "food"}

    # Only valid, clean, unpublished Dev questions are eligible; skip broken/duplicate files instead of crashing!
    by_id: dict[str, tuple[Path, dict]] = {}
    candidates = []
    for p in dev_files:
        qid = file_to_qid(p)
        if qid in by_id or qid in published_ids or (PROD_DIR / p.name).exists():
            print(f"Skipping duplicate or already-published Dev question: {p.name}", flush=True)
            continue
        try:
            raw = p.read_bytes()
            if raw[:2] == b"\x1f\x8b":
                raw = gzip.decompress(raw)
            q = json.loads(raw.decode("utf-8"))
        except Exception as exc:
            print(f"Skipping unreadable Dev question {p.name}: {exc}", flush=True)
            continue

        if not isinstance(q, dict):
            print(f"Skipping non-object Dev JSON file: {p.name}", flush=True)
            continue

        if not q.get("id"):
            q["id"] = qid
        raw_pack = str(q.get("pack", "")).strip()
        norm_pack = PACK_ALIASES.get(raw_pack, raw_pack)
        q["pack"] = norm_pack

        if q.get("id") != qid or norm_pack not in VALID_PACKS or not str(q.get("prompt", "")).strip():
            print(f"Skipping invalid Dev metadata {p.name} (id={q.get('id')!r}, pack={raw_pack!r})", flush=True)
            continue

        error = coverage_error(q)
        if error:
            print(f"Skipping undersized or unsupported Dev question {qid}: {error}", flush=True)
            continue

        answers = q.get("answers")
        if not isinstance(answers, list) or not answers:
            print(f"Skipping Dev question with no answers: {p.name}", flush=True)
            continue

        owners: dict[str, int] = {}
        bad_answer = None
        for i, e in enumerate(answers):
            if not isinstance(e, dict) or not isinstance(e.get("text"), str) or not isinstance(e.get("aliases", []), list):
                bad_answer = "invalid answer entry"
                break
            for label in [e["text"], *e.get("aliases", [])]:
                if not isinstance(label, str) or not normalize(label):
                    bad_answer = f"empty/invalid label {label!r}"
                    break
                key = normalize(label)
                if key in owners and owners[key] != i:
                    bad_answer = f"cross-answer collision {label!r}"
                    break
                owners[key] = i
            if bad_answer:
                break

        if bad_answer:
            print(f"Skipping Dev question {p.name}: {bad_answer}", flush=True)
            continue

        by_id[qid] = (p, q)
        candidates.append((qid, norm_pack))

    selected = select_daily(candidates, today.isoformat())
    if not selected:
        print(f"Dev cannot supply {DAILY_BATCH_SIZE} valid questions with at most {MAX_PER_PACK} per pack (eligible={len(candidates)}). Skipping without changes.", flush=True)
        return 0
    batch = [by_id[qid] for qid in selected]
    promoted_ids = [file_to_qid(p) for p, _ in batch]
    promoted_set = set(promoted_ids)

    if len(promoted_set) != DAILY_BATCH_SIZE or published_ids.intersection(promoted_set):
        raise RuntimeError("Selected batch contains duplicate/already published IDs")

    cur_day = int(sched["day"])
    next_day = cur_day + 1
    next_date = today.isoformat()

    # Freeze the previous Daily Dive exactly once.
    archives = sched.setdefault("archives", {})
    if str(cur_day) in archives:
        raise RuntimeError(f"Refusing to overwrite archive Day {cur_day}")
    archives[str(cur_day)] = list(sched["daily"])
    sched["day"] = next_day
    sched["dateKey"] = next_date
    sched["dailyId"] = f"beta-day-{next_day}"
    sched["daily"] = promoted_ids

    # Write normalized JSON to Prod and remove original from Dev.
    for p, q in batch:
        dest = PROD_DIR / f"{file_to_qid(p)}.json"
        dest.write_text(json.dumps(q, ensure_ascii=False) + "\n", encoding="utf-8")
        p.unlink()

    # Prune promoted IDs from optional queue.json
    if QUEUE_PATH.is_file() and queue_list:
        remaining_queue = [qid for qid in queue_list if qid not in promoted_set]
        QUEUE_PATH.write_text(json.dumps(remaining_queue, indent=2) + "\n", encoding="utf-8")

    SCHEDULE_PATH.write_text(json.dumps(sched, indent=2) + "\n", encoding="utf-8")
    print(
        f"Promoted {DAILY_BATCH_SIZE} dev questions (balanced random) -> Day {next_day} Daily Dive prod. Remaining in dev: {len(dev_files) - DAILY_BATCH_SIZE}",
        flush=True,
    )

    # Compile & publish new immutable bank revision
    subprocess.run([sys.executable, str(REPO / "scripts" / "auto_publish_from_source.py")], cwd=str(REPO), check=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
