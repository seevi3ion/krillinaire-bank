#!/usr/bin/env python3
"""
Daily 7-Dev-to-Prod Promoter (DISABLED by default until owner enables it).
Picks 7 validated questions from source/dev/questions/, promotes them to source/questions/,
sets them as Today's 7 Daily Dive questions in source/schedule.json,
rebuilds the live bank via auto_publish_from_source.py, and pushes to main.
"""
import glob
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime, timedelta, timezone
try:
    from zoneinfo import ZoneInfo
except Exception:
    ZoneInfo = None

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEV_DIR = os.path.join(ROOT, "source", "dev", "questions")
PROD_DIR = os.path.join(ROOT, "source", "questions")
SCHED_PATH = os.path.join(ROOT, "source", "schedule.json")


def run(cmd, check=True):
    res = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    if check and res.returncode != 0:
        raise RuntimeError(f"Command failed: {' '.join(cmd)}\n{res.stdout}\n{res.stderr}")
    return res


def target_israel_date_key() -> str:
    now_utc = datetime.now(timezone.utc)
    if ZoneInfo is not None:
        now_il = now_utc.astimezone(ZoneInfo("Asia/Jerusalem"))
    else:
        now_il = now_utc + timedelta(hours=2)
    # When running at 23:00 Israel time, we are publishing tomorrow's Daily Dive!
    if now_il.hour >= 22:
        now_il = now_il + timedelta(days=1)
    return now_il.strftime("%Y-%m-%d")


def main():
    in_ci = os.environ.get("GITHUB_ACTIONS") == "true"
    if not in_ci:
        run(["git", "pull", "--rebase", "--autostash", "origin", "main"], check=False)

    dev_files = sorted(p for p in glob.glob(os.path.join(DEV_DIR, "*.json")) if os.path.basename(p) != "_index.json")
    if len(dev_files) < 7:
        print(f"Not enough Dev questions ({len(dev_files)} < 7). Aborting.")
        return 1

    # STRICT: ONLY promote owner double-checked Dev questions (never unchecked!)
    scored = []
    for p in dev_files:
        try:
            d = json.load(open(p, encoding="utf-8"))
            if d.get("doubleChecked") is True:
                scored.append((len(d.get("answers") or []), p, d))
        except Exception:
            pass
    if len(scored) < 7:
        print(f"Not enough DOUBLE-CHECKED Dev questions ({len(scored)} < 7). Aborting.")
        return 1
    import random
    random.shuffle(scored)
    chosen = scored[:7]

    promoted_ids = []
    for _, src_path, data in chosen:
        fname = os.path.basename(src_path)
        dst_path = os.path.join(PROD_DIR, fname)
        shutil.move(src_path, dst_path)
        promoted_ids.append(data.get("id") or fname.replace(".json", ""))

    if os.path.exists(SCHED_PATH):
        sched = json.load(open(SCHED_PATH, encoding="utf-8"))
        prev_day = int(sched.get("day", 1))
        prev_daily = sched.get("daily") or []
        archives = sched.get("archives") or {}
        if prev_daily:
            archives[str(prev_day)] = prev_daily
        sched["day"] = prev_day + 1
        sched["dateKey"] = target_israel_date_key()
        sched["dailyId"] = f"beta-day-{sched['day']}"
        sched["daily"] = promoted_ids
        sched["archives"] = archives
        with open(SCHED_PATH, "w", encoding="utf-8") as f:
            json.dump(sched, f, indent=2)
            f.write("\n")

    run([sys.executable, os.path.join(ROOT, "scripts", "dedupe_bank.py"), "--fix"])
    pub_script = os.path.join(ROOT, "scripts", "auto_publish_from_source.py")
    if os.path.exists(pub_script):
        run([sys.executable, pub_script])

    if not in_ci:
        run(["git", "add", "source", "revisions", "latest.json", "staging/hourly-vetting/_index.json"])
        run(["git", "commit", "-m", f"chore(prod): promote 7 Dev questions to Day {sched['day']} ({sched['dateKey']})"])
        run(["git", "push", "origin", "main"])
    print(f"PROMOTED 7 Dev questions to Prod (Day {sched['day']} / {sched['dateKey']}): {promoted_ids}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
