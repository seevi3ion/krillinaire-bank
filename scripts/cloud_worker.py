#!/usr/bin/env python3
"""
Krillinaire Cloud Scripts Worker (GitHub Actions Worker).

Reads `status/scripts_control.json`, runs:
  1. An explicitly dispatched task (`--task <task_key>`) or script (`--script <path>`), OR
  2. Any task with `runNow: true`, OR
  3. On scheduled cron ticks (`--scheduled`), any task with `enabled: true` whose `frequency`
     matches the current UTC hour/day (`hourly`, `every_6h`, `every_12h`, `daily_00`, `daily_05`,
     `daily_06`, `daily_19`, `daily`, `weekly`).

Records full stdout/stderr, exit code, duration, and timestamps into `status/scripts_log.json`
and updates `lastRun`, `lastStatus`, and `runNow: false` in `status/scripts_control.json`.
"""
from __future__ import annotations

import argparse
import datetime
import json
import shlex
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CTRL_PATH = ROOT / "status" / "scripts_control.json"
LOG_PATH = ROOT / "status" / "scripts_log.json"


def utc_now() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc)


def should_run_on_schedule(task: dict, now: datetime.datetime) -> bool:
    if not task.get("enabled"):
        return False
    freq = str(task.get("frequency") or task.get("schedule") or "manual").strip().lower()
    if freq in ("manual", "on demand", "off", "disabled", ""):
        return False

    # Prevent double-running within the same 45-minute window
    last_raw = task.get("lastRun") or ""
    if last_raw:
        try:
            last_dt = datetime.datetime.fromisoformat(last_raw.replace("Z", "+00:00"))
            if last_dt.tzinfo is None:
                last_dt = last_dt.replace(tzinfo=datetime.timezone.utc)
            elapsed_min = (now - last_dt).total_seconds() / 60.0
            if elapsed_min < 45:
                return False
        except Exception:
            pass

    h = now.hour
    if freq == "daily_00_il":
        try:
            from zoneinfo import ZoneInfo
            il_now = now.astimezone(ZoneInfo("Asia/Jerusalem"))
            cycle_start = il_now.replace(hour=0, minute=0, second=0, microsecond=0)
            if not last_raw:
                return True
            last_dt = datetime.datetime.fromisoformat(last_raw.replace("Z", "+00:00"))
            if last_dt.tzinfo is None:
                last_dt = last_dt.replace(tzinfo=datetime.timezone.utc)
            return last_dt.astimezone(ZoneInfo("Asia/Jerusalem")) < cycle_start
        except Exception:
            return h == 22
    if freq == "daily_23_il":
        try:
            from zoneinfo import ZoneInfo
            il_now = now.astimezone(ZoneInfo("Asia/Jerusalem"))
            cycle_start = il_now.replace(hour=23, minute=0, second=0, microsecond=0)
            if il_now.hour < 23:
                cycle_start = cycle_start - datetime.timedelta(days=1)
            if not last_raw:
                return True
            last_dt = datetime.datetime.fromisoformat(last_raw.replace("Z", "+00:00"))
            if last_dt.tzinfo is None:
                last_dt = last_dt.replace(tzinfo=datetime.timezone.utc)
            return last_dt.astimezone(ZoneInfo("Asia/Jerusalem")) < cycle_start
        except Exception:
            return h == 21
    if freq == "hourly":
        return True
    if freq in ("every_2h", "2h"):
        return h % 2 == 0
    if freq in ("every_6h", "6h"):
        return h % 6 == 0
    if freq in ("every_12h", "12h"):
        return h % 12 == 0
    def missed_utc_cycle(target_hour: int) -> bool:
        cycle_start = now.replace(hour=target_hour, minute=0, second=0, microsecond=0)
        if now.hour < target_hour:
            cycle_start = cycle_start - datetime.timedelta(days=1)
        if not last_raw:
            return True
        try:
            ldt = datetime.datetime.fromisoformat(last_raw.replace("Z", "+00:00"))
            if ldt.tzinfo is None:
                ldt = ldt.replace(tzinfo=datetime.timezone.utc)
            return ldt < cycle_start
        except Exception:
            return h == target_hour

    if freq in ("daily_00", "daily"):
        return missed_utc_cycle(0)
    if freq in ("daily_05", "daily at 05:00 am"):
        return missed_utc_cycle(5)
    if freq in ("daily_06", "daily at 06:00 am"):
        return missed_utc_cycle(6)
    if freq == "daily_12":
        return missed_utc_cycle(12)
    if freq == "daily_19":
        return missed_utc_cycle(19)
    if freq == "weekly":
        return now.weekday() == 0 and h == 0
    return False


def execute_script(script_spec: str, extra_args: str = "") -> tuple[int, float, str]:
    full_cmd_str = f"{script_spec} {extra_args}".strip()
    parts = shlex.split(full_cmd_str)
    if not parts:
        return 1, 0.0, "Empty script command."
    script_rel = parts[0]
    script_path = ROOT / script_rel
    if not script_path.is_file():
        return 1, 0.0, f"Script file not found: {script_rel}"
    # Guard against recursive self-invocation
    if script_path.resolve() == Path(__file__).resolve():
        return 0, 0.0, "cloud_worker.py is the active orchestrator (already running)."

    t0 = time.time()
    proc = subprocess.run(
        [sys.executable, str(script_path), *parts[1:]],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        timeout=540,
    )
    dur = round(time.time() - t0, 2)
    combined = ((proc.stdout or "") + ("\n" + proc.stderr if proc.stderr else "")).strip()
    if len(combined) > 6000:
        combined = combined[:2000] + "\n...[truncated]...\n" + combined[-4000:]
    return proc.returncode, dur, combined or "(completed with no console output)"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--task", default="", help="Specific task key in scripts_control.json to run immediately")
    ap.add_argument("--script", default="", help="Specific script path (e.g. scripts/dedupe_bank.py --fix) to run immediately")
    ap.add_argument("--scheduled", action="store_true", help="Evaluate scheduled cron tasks")
    args = ap.parse_args()

    if not CTRL_PATH.is_file():
        print("status/scripts_control.json not found.")
        return 1

    ctrl = json.loads(CTRL_PATH.read_text(encoding="utf-8"))
    tasks: dict = ctrl.setdefault("tasks", {})

    logs_data = {"updatedAt": "", "runs": []}
    if LOG_PATH.is_file():
        try:
            logs_data = json.loads(LOG_PATH.read_text(encoding="utf-8"))
            if not isinstance(logs_data.get("runs"), list):
                logs_data["runs"] = []
        except Exception:
            logs_data = {"updatedAt": "", "runs": []}

    now = utc_now()
    to_run: list[tuple[str, dict, str]] = []

    if args.task and args.task in tasks:
        to_run.append((args.task, tasks[args.task], "manual_dispatch"))
    elif args.script:
        # Match existing task or create ad-hoc entry
        matched_key = next((k for k, v in tasks.items() if v.get("script") == args.script.split()[0]), "")
        if matched_key:
            to_run.append((matched_key, tasks[matched_key], "manual_dispatch"))
        else:
            adhoc_key = Path(args.script.split()[0]).stem
            tasks[adhoc_key] = {
                "name": adhoc_key,
                "script": args.script.split()[0],
                "args": " ".join(args.script.split()[1:]),
                "frequency": "manual",
                "enabled": False,
                "runNow": False,
            }
            to_run.append((adhoc_key, tasks[adhoc_key], "manual_dispatch"))
    else:
        for k, t in tasks.items():
            if t.get("runNow"):
                to_run.append((k, t, "run_now_flag"))
            elif args.scheduled and should_run_on_schedule(t, now):
                to_run.append((k, t, f"schedule:{t.get('frequency', 'daily')}"))

    if not to_run:
        print("No scripts queued or due at this tick.")
        return 0

    for key, task, reason in to_run:
        script_file = task.get("script") or ""
        extra_args = task.get("args") or ""
        print(f"=== Running [{key}] ({script_file} {extra_args}) reason={reason} ===")
        try:
            code, dur, output = execute_script(script_file, extra_args)
        except Exception as exc:
            code, dur, output = 1, 0.0, f"Exception: {exc}"

        ts_iso = utc_now().isoformat(timespec="seconds").replace("+00:00", "Z")
        status_str = "ok" if code == 0 else f"error (exit {code})"
        task["runNow"] = False
        task["lastRun"] = ts_iso
        task["lastStatus"] = status_str
        task["lastDurationSec"] = dur

        logs_data["runs"].insert(0, {
            "taskKey": key,
            "name": task.get("name") or key,
            "script": f"{script_file} {extra_args}".strip(),
            "reason": reason,
            "timestamp": ts_iso,
            "exitCode": code,
            "status": status_str,
            "durationSec": dur,
            "output": output,
        })
        print(f"=== Finished [{key}] -> {status_str} in {dur}s ===\n{output}\n")

    logs_data["runs"] = logs_data["runs"][:60]
    now_iso = utc_now().isoformat(timespec="seconds").replace("+00:00", "Z")
    logs_data["updatedAt"] = now_iso
    ctrl["updatedAt"] = now_iso

    CTRL_PATH.write_text(json.dumps(ctrl, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    LOG_PATH.write_text(json.dumps(logs_data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
