"""Run ordinary x64 startup and FLS probes directly under Wine."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
wine = os.environ.get("WINE") or shutil.which("wine")
if not wine:
    raise SystemExit("Wine not found. Set WINE to the Wine executable.")
wine = shutil.which(wine) or str(Path(wine).resolve())
with tempfile.TemporaryDirectory(prefix="cr-startup-probes-") as directory:
    env = dict(os.environ, WINEPREFIX=str(Path(directory) / "prefix"),
               WINEDEBUG="-all")
    startup = subprocess.run(
        [wine, str(root / "build/windows-startup-probe.exe")],
        cwd=root / "build", env=env, timeout=120)
    # Wine's Unix process status exposes only the low eight bits here.
    if startup.returncode != (0x51A7 & 0xff):
        raise SystemExit(f"Startup probe returned Unix status {startup.returncode}")
    fls = subprocess.run(
        [wine, str(root / "build/windows-fls-probe.exe")],
        cwd=root / "build", env=env, timeout=120)
    if fls.returncode not in (0x51A7 & 0xff, 0x51A8 & 0xff):
        raise SystemExit(f"FLS probe failed with Unix status {fls.returncode}")
    export = "missing" if fls.returncode == (0x51A7 & 0xff) else "present"
    print(f"PASS: ordinary PE entry point ran; FlsGetValue2 export {export}; FLS fallback passed")
