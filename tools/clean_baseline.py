"""Compare an ordinary Wine-only launch in a fresh dedicated prefix."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time

p = argparse.ArgumentParser()
p.add_argument("--wine", required=True, type=Path)
p.add_argument("--wineserver", required=True, type=Path)
p.add_argument("--helper", required=True, type=Path)
p.add_argument("--prefix", required=True, type=Path)
p.add_argument("--output", required=True, type=Path)
a = p.parse_args()
a.prefix = a.prefix.resolve()
if a.prefix.exists():
    raise SystemExit("Use a new prefix path for the clean baseline.")
a.output.mkdir(parents=True, exist_ok=False)
a.prefix.parent.mkdir(parents=True, exist_ok=True)
env = dict(os.environ)
for key in list(env):
    if key.startswith(("DXVK_", "CR_BRIDGE_")) or key in (
        "WINEDLLOVERRIDES", "VK_ICD_FILENAMES", "VK_DRIVER_FILES", "DISPLAY"
    ):
        env.pop(key, None)
env.update(WINEPREFIX=str(a.prefix), WINESERVER=str(a.wineserver.resolve()),
           WINELOADER=str(a.wine.resolve()), WINEDEBUG="-all,err+all")
summary = {"configuration": "fresh Wine prefix, no project bridge or DXVK",
           "stages": []}

def redact(text):
    text = re.sub(r"(?i)(https?://[^\s?\x22]+)\?[^\s\x22]+", r"\1?[redacted]", text)
    return re.sub(r"(?i)(authorization|cookie|ticket|token|password)(\s*[:=]\s*)[^\s,;]+",
                  r"\1\2[redacted]", text)

def run(name, args, timeout):
    with tempfile.TemporaryFile() as raw:
        start = time.monotonic()
        proc = subprocess.Popen([str(a.wine.resolve()), *map(str, args)], env=env,
                                stdout=raw, stderr=subprocess.STDOUT)
        expired = False
        try:
            code = proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            expired = True
            subprocess.run([str(a.wineserver.resolve()), "-k"], env=env,
                           capture_output=True, timeout=15)
            try:
                code = proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
                code = proc.wait()
        raw.seek(0)
        text = redact(raw.read().decode(errors="replace"))
        (a.output / (name + ".log")).write_text(text)
        summary["stages"].append({"stage": name, "exit_code": code, "timed_out": expired,
                                  "seconds": round(time.monotonic() - start, 2)})
        print(name, code, flush=True)
        return code, expired, text

try:
    code, expired, _ = run("wineboot", ["wineboot", "-u"], 120)
    if code or expired:
        raise SystemExit("Wine initialization failed")
    installer = Path.home() / "Downloads/RobloxPlayerInstaller.exe"
    code, expired, _ = run("installer", [installer], 180)
    players = sorted(a.prefix.glob("drive_c/users/*/AppData/Local/Roblox/Versions/*/RobloxPlayerBeta.exe"),
                     key=lambda f: f.stat().st_mtime, reverse=True)
    if not players:
        summary["blocker"] = "Installer did not place the Player in the fresh prefix."
    else:
        env["CR_PLAYER_EXE"] = "Z:" + str(players[0]).replace("/", "\\")
        _, _, text = run("player-status", [a.helper.resolve()], 110)
        status = re.search(r"windows_exit_code=(0x[0-9a-fA-F]+)", text)
        if status:
            summary["windows_exit_code"] = status.group(1)
        else:
            summary["blocker"] = "No Windows exit status was reported by the helper."
finally:
    (a.output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
