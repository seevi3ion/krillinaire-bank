"""Promote 10 dev questions per day (FIFO) from source/dev/questions/ to prod for the Daily Dive.

- All newly created, vetted, in-scope questions from ChatGPT land in `source/dev/questions/<id>.json`.
- Existing 30 live questions (Day 1 Archive + Day 2 Daily + First Endless) are `prod`.
- FIFO ordering:
    1. If `source/dev/queue.json` exists (list of question IDs), IDs listed there are promoted first in exact list order.
    2. Any remaining files in `source/dev/questions/` are ordered in deterministic FIFO order by:
       - `fifoOrder` / `creationNumber` (if present in `.json`), else
       - numeric prefix / sequence number in filename (e.g., `v11-vetted-031-...` before `v11-vetted-032-...`), else
       - lowercase filename.
- Each day this script promotes the next 10 dev questions in FIFO order:
    * Yesterday's Daily Dive moves immutably into `archives[prevDay]`.
    * The 10 promoted dev questions become today's `daily` (10-question Daily Dive) and move to `source/questions/`.
    * All remaining dev questions stay untouched in `source/dev/questions/`.
- Then invokes `scripts/auto_publish_from_source.py` to compile & publish the new live bank revision!
"""
from __future__ import annotations

import datetime
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from zoneinfo import ZoneInfo

from auto_publish_from_source import normalize, VALID_PACKS

REPO = Path(__file__).resolve().parents[1]
DEV_DIR = REPO / "source" / "dev" / "questions"
QUEUE_PATH = REPO / "source" / "dev" / "queue.json"
PROD_DIR = REPO / "source" / "questions"
SCHEDULE_PATH = REPO / "source" / "schedule.json"
DAILY_BATCH_SIZE = 10


def file_to_qid(p: Path) -> str:
    name = p.name
    for suf in (".json.gz", ".json.bin", ".json"):
        if name.endswith(suf):
            return name[: -len(suf)]
    return p.stem


def fifo_sort_key(p: Path, queue_index: dict[str, int]) -> tuple[int, int, int, str]:
    qid = file_to_qid(p)
    if qid in queue_index:
        return (0, queue_index[qid], 0, p.name.lower())

    # Check optional explicit fifoOrder / creationNumber inside plain .json
    if p.name.endswith(".json"):
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            for key in ("fifoOrder", "creationNumber"):
                val = data.get(key)
                if isinstance(val, int):
                    return (1, val, 0, p.name.lower())
        except Exception:
            pass

    # Fallback: extract sequence number from filename (e.g. v11-vetted-031-... -> 31)
    m = re.search(r"(?:^|[-_])(\d{2,6})(?:[-_.]|$)", p.name)
    if m:
        return (2, int(m.group(1)), 0, p.name.lower())

    return (3, 0, 0, p.name.lower())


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
    queue_index = {qid: idx for idx, qid in enumerate(queue_list)}

    dev_files = sorted(
        [
            p
            for p in DEV_DIR.iterdir()
            if p.is_file()
            and (p.name.endswith(".json") or p.name.endswith(".json.gz") or p.name.endswith(".json.bin"))
        ],
        key=lambda p: fifo_sort_key(p, queue_index),
    )

    if len(dev_files) < DAILY_BATCH_SIZE:
        print(
            f"Only {len(dev_files)} dev questions waiting (need {DAILY_BATCH_SIZE} for daily promotion). Skipping promotion.",
            flush=True,
        )
        return 0

    batch = dev_files[:DAILY_BATCH_SIZE]
    promoted_ids = [file_to_qid(p) for p in batch]
    promoted_set = set(promoted_ids)

    # Preflight the entire FIFO head before moving any files.
    published_ids = set(sched["daily"] + sched["firstEndless"] + sched.get("extraEndless", []))
    for archived_ids in sched.get("archives", {}).values():
        published_ids.update(archived_ids)
    if len(promoted_set) != DAILY_BATCH_SIZE or published_ids.intersection(promoted_set):
        raise RuntimeError("FIFO batch contains duplicate/already published IDs")

    for p in batch:
        if (PROD_DIR / p.name).exists():
            raise RuntimeError(f"Prod destination already exists: {p.name}")
        raw = p.read_bytes()
        if raw[:2] == b"\x1f\x8b":
            import gzip
            raw = gzip.decompress(raw)
        q = json.loads(raw.decode("utf-8"))
        if q.get("id") != file_to_qid(p) or q.get("pack") not in VALID_PACKS or not str(q.get("prompt", "")).strip():
            raise RuntimeError(f"Invalid queued question metadata: {p.name}")
        answers = q.get("answers")
        if not isinstance(answers, list) or len(answers) < 21:
            raise RuntimeError(f"Insufficient answers: {p.name}")
        owners: dict[str, int] = {}
        for i, e in enumerate(answers):
            if not isinstance(e, dict) or not isinstance(e.get("text"), str) or not isinstance(e.get("aliases", []), list):
                raise RuntimeError(f"Invalid answer entry: {p.name}")
            for label in [e["text"], *e.get("aliases", [])]:
                if not isinstance(label, str) or not normalize(label):
                    raise RuntimeError(f"Invalid answer or alias: {p.name}")
                key = normalize(label)
                if key in owners and owners[key] != i:
                    raise RuntimeError(f"Cross-answer normalized collision {label!r}: {p.name}")
                owners[key] = i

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

    # Move only the 10 promoted FIFO files from dev -> prod (remaining stay in dev)
    for p in batch:
        shutil.move(str(p), str(PROD_DIR / p.name))

    # Prune promoted IDs from optional queue.json
    if QUEUE_PATH.is_file() and queue_list:
        remaining_queue = [qid for qid in queue_list if qid not in promoted_set]
        QUEUE_PATH.write_text(json.dumps(remaining_queue, indent=2) + "\n", encoding="utf-8")

    SCHEDULE_PATH.write_text(json.dumps(sched, indent=2) + "\n", encoding="utf-8")
    print(
        f"Promoted {DAILY_BATCH_SIZE} dev questions (FIFO) -> Day {next_day} Daily Dive prod. Remaining in dev: {len(dev_files) - DAILY_BATCH_SIZE}",
        flush=True,
    )

    # Compile & publish new immutable bank revision
    subprocess.run([sys.executable, str(REPO / "scripts" / "auto_publish_from_source.py")], cwd=str(REPO), check=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
