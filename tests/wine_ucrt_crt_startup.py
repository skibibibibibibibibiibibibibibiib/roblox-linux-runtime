"""Verify Wine's normal UCRT mainCRTStartup path with a real Windows PE."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
wine = os.environ.get("WINE") or shutil.which("wine")
if not wine:
    raise SystemExit("Wine not found; set WINE to the runtime under test.")
wine = shutil.which(wine) or str(Path(wine).resolve())
target = root / "build/windows-ucrt-crt-startup-probe.exe"

external_prefix = os.environ.get("WINEPREFIX")
temporary = None
if external_prefix:
    prefix = Path(external_prefix).resolve()
else:
    temporary = tempfile.TemporaryDirectory(prefix="cr-ucrt-startup-")
    prefix = Path(temporary.name) / "prefix"

env = dict(os.environ, WINEPREFIX=str(prefix), WINEDEBUG="-all")
run = subprocess.run(
    [wine, str(target)], cwd=target.parent, env=env, timeout=120,
    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
if temporary:
    temporary.cleanup()
if run.returncode != 0x41:
    raise SystemExit(
        "UCRT CRT startup PE failed; expected the initializer/main sentinel "
        f"0x41, got Unix status 0x{run.returncode & 0xff:02x}")
print("PASS: Wine UCRT mainCRTStartup ran CRT initializers and called main")
