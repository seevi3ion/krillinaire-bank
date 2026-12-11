"""PC Control Watcher for Krillinaire Admin Board.
Reads status/scripts_control.json from seevi3ion/krillinaire-bank, applies Windows Scheduled Task
ON/OFF toggles, and executes any script with runNow=true, then pushes updated lastRun back to Git."""
import datetime
import json
import subprocess
from pathlib import Path

BANK_REPO = Path(r"C:\Users\nijui\.gemini\antigravity\scratch\krillinaire-bank")
CTRL_PATH = BANK_REPO / "status" / "scripts_control.json"


def run_ps(cmd: str) -> None:
    subprocess.run(["powershell", "-NoProfile", "-Command", cmd], check=False)


def main() -> None:
    subprocess.run(["git", "-C", str(BANK_REPO), "pull", "--rebase", "--autostash", "origin", "main"], check=False)
    if not CTRL_PATH.exists():
        return
    data = json.loads(CTRL_PATH.read_text(encoding="utf-8"))
    dirty = False
    for key, t in data.get("tasks", {}).items():
        wt = t.get("windowsTask", "")
        if wt and wt.startswith("Krillinaire-"):
            action = "Enable-ScheduledTask" if t.get("enabled") else "Disable-ScheduledTask"
            run_ps(f"{action} -TaskName '{wt}' -ErrorAction SilentlyContinue")
        if t.get("runNow"):
            script = t.get("script", "")
            if script:
                if script == "run_2h_batch.py":
                    full = r"C:\Users\nijui\.gemini\antigravity\brain\40af2811-ce93-47ea-a2e9-54aeb3442069\scratch\run_2h_batch.py"
                    subprocess.run(["python", full], cwd=str(BANK_REPO), check=False)
                else:
                    parts = script.split()
                    subprocess.run(["python"] + parts, cwd=str(BANK_REPO), check=False)
            t["runNow"] = False
            t["lastRun"] = datetime.datetime.now().isoformat(timespec="seconds")
            dirty = True
    if dirty:
        data["updatedAt"] = datetime.datetime.now().isoformat(timespec="seconds")
        CTRL_PATH.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        subprocess.run(["git", "-C", str(BANK_REPO), "add", "status/scripts_control.json"], check=False)
        subprocess.run(["git", "-C", str(BANK_REPO), "commit", "-m", "chore(scripts): executed requested PC script run"], check=False)
        subprocess.run(["git", "-C", str(BANK_REPO), "push", "origin", "main"], check=False)


if __name__ == "__main__":
    main()
