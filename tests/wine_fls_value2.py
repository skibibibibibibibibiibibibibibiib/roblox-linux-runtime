"""Run the FlsGetValue2 PE against a Wine build that exports the API."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
wine = os.environ.get("WINE") or shutil.which("wine")
if not wine:
    raise SystemExit("Wine not found. Set WINE to the patched Wine executable.")
wine = shutil.which(wine) or str(Path(wine).resolve())

external_prefix = os.environ.get("WINEPREFIX")
temporary = None
if external_prefix:
    prefix = Path(external_prefix).resolve()
else:
    temporary = tempfile.TemporaryDirectory(prefix="cr-fls-value2-")
    prefix = Path(temporary.name) / "prefix"

env = dict(os.environ, WINEPREFIX=str(prefix), WINEDEBUG="-all")
run = subprocess.run(
    [wine, str(root / "build/windows-fls-value2-probe.exe")],
    cwd=root / "build", env=env, timeout=120)
if run.returncode != (0x41 & 0xff):
    if temporary:
        temporary.cleanup()
    raise SystemExit(
        "FlsGetValue2 PE failed; expected the LastError-preserving FLS "
        f"sentinel (0x41), got Unix status 0x{run.returncode & 0xff:02x}")
attach = subprocess.run(
    [wine, str(root / "build/windows-fls-value2-attach-probe.exe")],
    cwd=root / "build", env=env, timeout=120)
if temporary:
    temporary.cleanup()
if attach.returncode != (0x41 & 0xff):
    raise SystemExit(
        "FlsGetValue2 DLL-attach PE failed; expected empty/populated FLS and "
        "LastError preservation sentinel (0x41), "
        f"got Unix status 0x{attach.returncode & 0xff:02x}")
print("PASS: kernelbase/kernel32 FlsGetValue2 lookup, fiber-local values, "
      "LastError preservation, and DLL_PROCESS_ATTACH execution")
