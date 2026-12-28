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
    env = dict(os.environ, WINEPREFIX=str(Path(directory) / "prefix"),
               WINEDEBUG="-all",
               CR_PLAYER_EXE="Z:" + str(root / "build/status-child.exe").replace("/", "\\"))
    run = subprocess.run([wine, str(root / "build/process-status.exe")], env=env,
                         text=True, capture_output=True, timeout=120)
    if run.returncode or "created_pid=0x" not in run.stdout or \
            "windows_exit_code=0xc00000bb" not in run.stdout.lower():
        raise SystemExit("Synthetic process status test failed")
    print("PASS: synthetic child created and full Windows exit status retrieved")
