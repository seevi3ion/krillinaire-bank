"""Promote 20 dev questions per day (10 Daily + 10 Endless) from source/dev/questions/ to prod.

- All newly created questions from ChatGPT land in `source/dev/questions/<id>.json`.
- Existing 30 live questions (Day 1 Archive + Day 2 Daily + First Endless) are `prod`.
- Each day this script promotes the next 20 dev questions:
    * 10 -> new Daily Dive (yesterday's Daily moves immutably into archives)
    * 10 -> Endless pool (extraEndless)
  and keeps all remaining questions in `source/dev/questions/`.
- Then invokes `scripts/auto_publish_from_source.py` to publish the new live bank revision!
"""
from __future__ import annotations

import datetime
import json
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
DEV_DIR = REPO / "source" / "dev" / "questions"
PROD_DIR = REPO / "source" / "questions"
SCHEDULE_PATH = REPO / "source" / "schedule.json"


def main() -> int:
    DEV_DIR.mkdir(parents=True, exist_ok=True)
    PROD_DIR.mkdir(parents=True, exist_ok=True)
    sched = json.loads(SCHEDULE_PATH.read_text(encoding="utf-8"))

    # Find sorted candidate dev question files
    dev_files = sorted(
        [p for p in DEV_DIR.iterdir() if p.is_file() and (p.name.endswith(".json") or p.name.endswith(".json.gz") or p.name.endswith(".json.bin"))],
        key=lambda p: p.name.lower(),
    )
    if len(dev_files) < 20:
        print(f"Only {len(dev_files)} dev questions waiting (need 20 for daily promotion). Skipping promotion.", flush=True)
        return 0

    batch = dev_files[:20]
    new_daily_files = batch[:10]
    new_endless_files = batch[10:20]

    def file_to_qid(p: Path) -> str:
        name = p.name
        for suf in (".json.gz", ".json.bin", ".json"):
            if name.endswith(suf):
                return name[: -len(suf)]
        return p.stem

    cur_day = int(sched["day"])
    next_day = cur_day + 1
    prev_date = datetime.date.fromisoformat(sched["dateKey"])
    next_date = (prev_date + datetime.timedelta(days=1)).isoformat()

    # Move yesterday's Daily immutably into archives
    sched.setdefault("archives", {})[str(cur_day)] = list(sched["daily"])
    sched["day"] = next_day
    sched["dateKey"] = next_date
    sched["dailyId"] = f"beta-day-{next_day}"
    sched["daily"] = [file_to_qid(p) for p in new_daily_files]
    sched.setdefault("extraEndless", []).extend(file_to_qid(p) for p in new_endless_files)

    # Move only those 20 promoted files from dev -> prod (remaining stay in dev!)
    for p in batch:
        shutil.move(str(p), str(PROD_DIR / p.name))

    SCHEDULE_PATH.write_text(json.dumps(sched, indent=2) + "\n", encoding="utf-8")
    print(f"Promoted 20 dev questions -> Day {next_day} prod (10 Daily + 10 Endless). Remaining in dev: {len(dev_files) - 20}", flush=True)

    # Compile & publish new immutable bank revision
    subprocess.run([sys.executable, str(REPO / "scripts" / "auto_publish_from_source.py")], cwd=str(REPO), check=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
