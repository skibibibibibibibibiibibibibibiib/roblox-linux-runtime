"""Run the Windows D3D11 test on an isolated X display with DXVK."""
import os
from pathlib import Path
import re
import select
import shutil
import subprocess
import tempfile
import time

root = Path(__file__).resolve().parents[1]
def executable(key, default):
    value = os.environ.get(key) or shutil.which(default)
    if not value:
        raise SystemExit(f"Set {key} to the {default} executable.")
    return str(Path(shutil.which(value) or value).resolve())

wine = executable("WINE", "wine")
xvfb = executable("XVFB", "Xvfb")
dxvk = os.environ.get("DXVK_X64")
if not dxvk or not all((Path(dxvk) / name).is_file() for name in ("d3d11.dll", "dxgi.dll")):
    raise SystemExit("Set DXVK_X64 to the DXVK x64 DLL directory.")

with tempfile.TemporaryDirectory(prefix="cr-gui-") as directory:
    tmp = Path(directory)
    app = tmp / "app"
    app.mkdir()
    for name in ("window-test.exe", "compatwin.dll"):
        shutil.copy2(root / "build/v2" / name, app / name)
    for name in ("d3d11.dll", "dxgi.dll"):
        shutil.copy2(Path(dxvk) / name, app / name)
    runtime = tmp / "runtime"
    runtime.mkdir(mode=0o700)
    display_read, display_write = os.pipe()
    with (tmp / "xvfb.log").open("w") as xs, (tmp / "bridge.log").open("w") as bs:
        display = subprocess.Popen([xvfb, "-displayfd", str(display_write),
                                    "-screen", "0", "1280x800x24", "-nolisten", "tcp"],
                                   pass_fds=(display_write,), stdout=xs, stderr=xs)
        os.close(display_write)
        server = None
        try:
            if not select.select([display_read], [], [], 15)[0]:
                raise RuntimeError("Xvfb did not start")
            number = os.read(display_read, 32).decode().strip()
            if not number:
                raise RuntimeError((tmp / "xvfb.log").read_text())
            server = subprocess.Popen([root / "build/bridge-v2-server"], stdout=bs)
            deadline = time.monotonic() + 10
            port = None
            while not port:
                match = re.search(r"ready port=(\d+)", (tmp / "bridge.log").read_text())
                if match:
                    port = match.group(1)
                elif server.poll() is not None or time.monotonic() > deadline:
                    raise RuntimeError("Bridge did not start")
                else:
                    time.sleep(0.02)
            env = dict(os.environ)
            for key in ("WAYLAND_DISPLAY", "XAUTHORITY"):
                env.pop(key, None)
            env.update(DISPLAY=":" + number, XDG_RUNTIME_DIR=str(runtime),
                       XDG_SESSION_TYPE="x11", WINEPREFIX=str(tmp / "prefix"),
                       WINEDEBUG="-all", WINEDLLOVERRIDES="compatwin=n;d3d11,dxgi=n",
                       CR_BRIDGE_PORT=port, CR_GUI_TEST="1",
                       CR_GUI_REPORT="Z:" + str(tmp / "report.txt").replace("/", "\\"),
                       DXVK_LOG_PATH=str(tmp), DXVK_LOG_LEVEL="info")
            if os.environ.get("GUI_SOFTWARE_VULKAN") == "1":
                env["VK_ICD_FILENAMES"] = "/usr/share/vulkan/icd.d/lvp_icd.json"
            run = subprocess.run([wine, str(app / "window-test.exe")], cwd=app, env=env,
                                 capture_output=True, text=True, timeout=150)
            report = (tmp / "report.txt").read_text() if (tmp / "report.txt").exists() else ""
            logs = list(tmp.glob("*d3d11.log")) + list(tmp.glob("*dxgi.log"))
            print(report, end="")
            if run.returncode or not report:
                raise RuntimeError(f"GUI exit {run.returncode}\n{run.stderr[-4000:]}\n"
                                   + "\n".join(p.read_text()[-2000:] for p in logs))
            values = dict(line.split("=", 1) for line in report.splitlines())
            for key in ("frames", "resizes", "focus", "keys", "clicks", "pixel_checks", "closed", "bridge"):
                if int(values[key]) < (2 if key in ("resizes", "pixel_checks") else 1):
                    raise RuntimeError(f"Missing GUI evidence: {key}")
            if values["failure"] != "00000000":
                raise RuntimeError("D3D11 failure: " + values["failure"])
            if not logs or not any("DXVK" in p.read_text(errors="replace") for p in logs):
                raise RuntimeError("No DXVK log evidence")
            evidence = (tmp / "bridge.log").read_text()
            if not all(f"op={op} error=0" in evidence for op in (1, 4, 5)):
                raise RuntimeError("GUI did not call Linux bridge")
            print("PASS: D3D11 presentation, pixel readback, window events, input, DXVK and Linux bridge")
        finally:
            os.close(display_read)
            if server:
                server.terminate()
                try:
                    server.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    server.kill()
                    server.wait()
            display.terminate()
            try:
                display.wait(timeout=5)
            except subprocess.TimeoutExpired:
                display.kill()
                display.wait()
