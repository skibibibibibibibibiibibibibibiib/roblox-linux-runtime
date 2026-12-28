"""Run an unmodified official Player in a dedicated Wine prefix."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time

p = argparse.ArgumentParser()
p.add_argument("--wine", required=True, type=Path)
p.add_argument("--wineserver", required=True, type=Path)
p.add_argument("--dxvk", required=True, type=Path)
p.add_argument("--prefix", required=True, type=Path)
p.add_argument("--output", required=True, type=Path)
p.add_argument("--installer", type=Path, default=Path.home() / "Downloads/RobloxPlayerInstaller.exe")
p.add_argument("--player", type=Path)
p.add_argument("--status-helper", type=Path)
p.add_argument("--seconds", type=int, default=90)
a = p.parse_args()
a.prefix = a.prefix.resolve()
a.output = a.output.resolve()
a.output.mkdir(parents=True, exist_ok=False)
a.prefix.parent.mkdir(parents=True, exist_ok=True)
if not os.environ.get("WAYLAND_DISPLAY"):
    raise SystemExit("A Wayland session is required.")
env = dict(os.environ)
env.pop("DISPLAY", None)
env.update(WINEPREFIX=str(a.prefix), WINESERVER=str(a.wineserver.resolve()),
           WINELOADER=str(a.wine.resolve()), WINEDEBUG="-all,err+all",
           WINEDLLOVERRIDES="d3d11,dxgi=n,b")
summary = {"prefix": str(a.prefix), "stages": [], "player_found": False}
bridge = None
bridge_log = None

def redact(text):
    text = re.sub(r"(?i)(https?://[^\s?\x22]+)\?[^\s\x22]+", r"\1?[redacted]", text)
    text = re.sub(r"(?i)(authorization|cookie|ticket|token|password)(\s*[:=]\s*)[^\s,;]+",
                  r"\1\2[redacted]", text)
    return text

def run(stage, command, seconds):
    with tempfile.TemporaryFile() as raw:
        start = time.monotonic()
        proc = subprocess.Popen([str(a.wine.resolve()), *map(str, command)], env=env,
                                stdout=raw, stderr=subprocess.STDOUT)
        timed_out = False
        try:
            code = proc.wait(timeout=seconds)
        except subprocess.TimeoutExpired:
            timed_out = True
            subprocess.run([str(a.wineserver.resolve()), "-k"], env=env,
                           capture_output=True, timeout=15)
            try:
                code = proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
                code = proc.wait()
        raw.seek(0)
        (a.output / (stage + ".log")).write_text(redact(raw.read().decode(errors="replace")))
        result = {"stage": stage, "exit_code": code, "timed_out": timed_out,
                  "elapsed_seconds": round(time.monotonic() - start, 2)}
        summary["stages"].append(result)
        print(json.dumps(result), flush=True)
        return code, timed_out

def players():
    users = a.prefix / "drive_c/users"
    if not users.exists():
        return []
    return sorted(users.glob("*/AppData/Local/Roblox/Versions/*/RobloxPlayerBeta.exe"),
                  key=lambda f: f.stat().st_mtime, reverse=True)

try:
    if not (a.prefix / "system.reg").exists():
        code, timeout = run("wineboot", ["wineboot", "-u"], 120)
        if code or timeout:
            raise SystemExit("Wine prefix initialization failed.")
    system32 = a.prefix / "drive_c/windows/system32"
    for name in ("d3d11.dll", "dxgi.dll"):
        source, dest = a.dxvk / name, system32 / name
        if not source.is_file():
            raise SystemExit(f"Missing DXVK library: {source}")
        if dest.exists() or dest.is_symlink():
            dest.unlink()
        shutil.copy2(source, dest)
    bridge_log = (a.output / "bridge.log").open("w")
    server = Path(__file__).resolve().parents[1] / "build/bridge-v2-server"
    bridge = subprocess.Popen([str(server)], stdout=bridge_log)
    deadline = time.monotonic() + 10
    while True:
        match = re.search(r"ready port=(\d+)", (a.output / "bridge.log").read_text())
        if match:
            env["CR_BRIDGE_PORT"] = match.group(1)
            break
        if bridge.poll() is not None or time.monotonic() > deadline:
            raise SystemExit("Bridge server failed to start.")
        time.sleep(0.02)
    found = [a.player.resolve()] if a.player else players()
    if not found:
        if not a.installer.is_file():
            raise SystemExit("Official installer not found.")
        run("installer", [a.installer.resolve()], 180)
        found = players()
    if found:
        summary["player_found"] = True
        summary["player"] = str(found[0])
        dxlogs = a.output / "dxvk"
        dxlogs.mkdir()
        env.update(DXVK_LOG_PATH=str(dxlogs), DXVK_LOG_LEVEL="info")
        if a.status_helper:
            env["CR_PLAYER_EXE"] = "Z:" + str(found[0]).replace("/", "\\")
            run("player-status", [a.status_helper.resolve()], a.seconds + 20)
            status_log = (a.output / "player-status.log").read_text()
            match = re.search(r"windows_exit_code=(0x[0-9a-fA-F]+)", status_log)
            if match:
                summary["windows_exit_code"] = match.group(1)
            else:
                summary["status_helper_result"] = "No Windows exit status reported"
        else:
            run("player", [found[0]], a.seconds)
    else:
        summary["blocker"] = "No RobloxPlayerBeta.exe was installed in the isolated prefix."
    log_root = a.prefix / "drive_c/users"
    app_logs = a.output / "roblox-logs"
    for f in log_root.glob("*/AppData/Local/Roblox/logs/*.log"):
        if not app_logs.exists():
            app_logs.mkdir()
        (app_logs / f.name).write_text(redact(f.read_text(errors="replace")))
finally:
    if bridge:
        bridge.terminate()
        try:
            bridge.wait(timeout=10)
        except subprocess.TimeoutExpired:
            bridge.kill()
            bridge.wait()
    if bridge_log:
        bridge_log.close()
    (a.output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
