"""Verify the status helper using an ordinary synthetic Windows child."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
wine = os.environ.get("WINE") or shutil.which("wine")
if not wine:
    raise SystemExit("Wine not found. Set WINE to the Wine executable.")
with tempfile.TemporaryDirectory(prefix="cr-status-test-") as directory:
    prefix = str(Path(directory) / "prefix")
    for name in ("status-child.exe", "status-ntterminate-child.exe"):
        target = root / "build" / name
        env = dict(os.environ, WINEPREFIX=prefix, WINEDEBUG="-all",
                   CR_PLAYER_EXE="Z:" + str(target).replace("/", "\\"))
        run = subprocess.run([wine, str(root / "build/process-status.exe")],
                             env=env, text=True, capture_output=True, timeout=120)
        if run.returncode or "created_pid=0x" not in run.stdout or \
                "windows_exit_code=0xc00000bb" not in run.stdout.lower():
            raise SystemExit(f"Process status test failed for {name}: {run.stdout}")
        print(f"PASS: {name} created; full Windows exit status retrieved")
