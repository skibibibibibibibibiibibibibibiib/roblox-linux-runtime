"""Visible native-Wayland hardware test. Does not inject input outside the app."""
import argparse
import csv
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time

parser = argparse.ArgumentParser()
parser.add_argument("--output", required=True, type=Path)
parser.add_argument("--seconds", type=int, default=120)
args = parser.parse_args()
if not 15 <= args.seconds <= 3600:
    raise SystemExit("--seconds must be between 15 and 3600")
root = Path(__file__).resolve().parents[1]
wine = os.environ.get("WINE") or shutil.which("wine")
dxvk = os.environ.get("DXVK_X64")
if not wine or not dxvk or not os.environ.get("WAYLAND_DISPLAY"):
    raise SystemExit("Set WINE and DXVK_X64 and run in a Wayland session.")
wine = shutil.which(wine) or str(Path(wine).resolve())
out = args.output.resolve()
out.mkdir(parents=True, exist_ok=False)

def cpu_ticks(pid):
    try:
        fields = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
        return int(fields[11]) + int(fields[12])
    except (OSError, IndexError, ValueError):
        return None

def gpu_sample():
    result = subprocess.run(
        ["nvidia-smi", "--query-gpu=name,driver_version,utilization.gpu,utilization.memory,memory.used,temperature.gpu",
         "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=5)
    return result.stdout.strip() if result.returncode == 0 else "unavailable"

with tempfile.TemporaryDirectory(prefix="cr-hardware-") as directory:
    tmp = Path(directory)
    app = tmp / "app"
    app.mkdir()
    dxlogs = out / "dxvk"
    dxlogs.mkdir()
    for name in ("window-test.exe", "compatwin.dll"):
        shutil.copy2(root / "build/v2" / name, app / name)
    for name in ("d3d11.dll", "dxgi.dll"):
        shutil.copy2(Path(dxvk) / name, app / name)
    env = dict(os.environ)
    env.pop("DISPLAY", None)
    env.pop("CR_GUI_TEST", None)
    env.update(WINEPREFIX=str(tmp / "prefix"), WINEDEBUG="+loaddll",
               WINEDLLOVERRIDES="compatwin=n;d3d11,dxgi=n",
               CR_GUI_HARDWARE="1", CR_GUI_SECONDS=str(args.seconds),
               CR_GUI_PROGRESS="Z:" + str(tmp / "progress.txt").replace("/", "\\"),
               CR_GUI_REPORT="Z:" + str(tmp / "report.txt").replace("/", "\\"),
               DXVK_LOG_PATH=str(dxlogs), DXVK_LOG_LEVEL="info")
    with (out / "bridge.log").open("w") as log, (tmp / "wine.log").open("w") as wine_log:
        server = subprocess.Popen([root / "build/bridge-v2-server"], stdout=log)
        app_proc = None
        try:
            deadline = time.monotonic() + 10
            port = None
            while not port:
                m = re.search(r"ready port=(\d+)", (out / "bridge.log").read_text())
                if m:
                    port = m.group(1)
                elif server.poll() is not None or time.monotonic() > deadline:
                    raise RuntimeError("Bridge startup failed")
                else:
                    time.sleep(0.02)
            env["CR_BRIDGE_PORT"] = port
            with (out / "utilization.csv").open("w", newline="") as stream:
                writer = csv.writer(stream)
                writer.writerow(["elapsed_s", "app_cpu_percent_one_core", "nvidia_smi_global"])
                stream.flush()
                app_proc = subprocess.Popen([wine, str(app / "window-test.exe")], cwd=app,
                                            env=env, stdout=wine_log, stderr=wine_log)
                start = prev_time = time.monotonic()
                prev_ticks = cpu_ticks(app_proc.pid)
                hz = os.sysconf("SC_CLK_TCK")
                while app_proc.poll() is None:
                    time.sleep(1)
                    now = time.monotonic()
                    ticks = cpu_ticks(app_proc.pid)
                    cpu = (100 * (ticks - prev_ticks) / hz / (now - prev_time)
                           if ticks is not None and prev_ticks is not None else None)
                    writer.writerow([round(now - start, 2), round(cpu, 2) if cpu is not None else "",
                                     gpu_sample()])
                    stream.flush()
                    prev_time, prev_ticks = now, ticks
                    if now - start > args.seconds + 45:
                        app_proc.terminate()
                        app_proc.wait(timeout=10)
                        raise RuntimeError("GUI test exceeded its deadline")
            report = (tmp / "report.txt").read_text() if (tmp / "report.txt").exists() else ""
            (out / "window-report.txt").write_text(report)
            raw = (tmp / "wine.log").read_text(errors="replace")
            selected = [line for line in raw.splitlines()
                        if any(word in line.lower() for word in
                               ("winewayland.drv", "winex11.drv", "err:", "warn:", "failed"))]
            (out / "wine-driver.log").write_text("\n".join(selected) + "\n")
            dxtext = "\n".join(p.read_text(errors="replace") for p in dxlogs.glob("*.log"))
            values = dict(line.split("=", 1) for line in report.splitlines() if "=" in line)
            checks = {
                "process_exit_zero": app_proc.returncode == 0,
                "wayland_driver_loaded": "winewayland.drv" in raw.lower(),
                "rtx_5070_in_dxvk_log": "NVIDIA GeForce RTX 5070" in dxtext,
                "bridge_used": values.get("bridge") == "1",
                "fullscreen_round_trip": int(values.get("fullscreen_changes", 0)) >= 2,
                "second_window_rendered": int(values.get("secondary_frames", 0)) > 0,
                "focus_changed": int(values.get("focus_lost", 0)) > 0,
                "keyboard_received": int(values.get("keys", 0)) > 0,
                "mouse_received": int(values.get("clicks", 0)) > 0,
                "rendering_and_resize": int(values.get("pixel_checks", 0)) >= 2,
                "no_graphics_error": values.get("failure") == "00000000" and values.get("extended_error") == "0",
            }
            summary = {"requested_seconds": args.seconds, "exit_code": app_proc.returncode,
                       "checks": checks, "window_report": values,
                       "notes": ["GPU utilization is system-wide.",
                                 "CPU is sampled from the Wine application PID.",
                                 "Input may include synthetic Wine SendInput events."]}
            (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
            print(json.dumps(summary, indent=2))
            if not all(checks.values()):
                raise SystemExit(f"Some checks failed or need manual input. See {out}")
        finally:
            if app_proc and app_proc.poll() is None:
                app_proc.terminate()
                try:
                    app_proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    app_proc.kill()
                    app_proc.wait()
            wine_log.flush()
            for name in ("progress.txt", "report.txt"):
                if (tmp / name).exists():
                    shutil.copy2(tmp / name, out / name)
            if (tmp / "wine.log").exists() and not (out / "wine-driver.log").exists():
                raw = (tmp / "wine.log").read_text(errors="replace")
                lines = [line for line in raw.splitlines() if any(
                    term in line.lower() for term in
                    ("winewayland.drv", "winex11.drv", "err:", "warn:", "failed"))]
                (out / "wine-driver.log").write_text("\n".join(lines) + "\n")
            wineserver = os.environ.get("WINESERVER") or shutil.which("wineserver")
            if wineserver:
                subprocess.run([wineserver, "-k"], env=env, timeout=10,
                               capture_output=True)
            server.terminate()
            try:
                server.wait(timeout=10)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait()
