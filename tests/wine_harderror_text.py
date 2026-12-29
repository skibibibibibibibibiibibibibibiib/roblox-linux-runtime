"""Check that a patched Wine reports the text of a service-notification hard error."""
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

with tempfile.TemporaryDirectory(prefix="cr-harderror-text-") as directory:
    prefix = os.environ.get("WINEPREFIX") or str(Path(directory) / "prefix")
    env = dict(os.environ, WINEPREFIX=prefix, WINEDEBUG="-all,err+ntdll", LC_ALL="C.UTF-8")
    # A fresh prefix would otherwise wait on the Mono and Gecko install dialogs.
    env.setdefault("WINEDLLOVERRIDES", "mscoree,mshtml=")
    run = subprocess.run(
        [wine, str(root / "build/windows-harderror-text-probe.exe")],
        cwd=root / "build", env=env, timeout=120, stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT)
output = run.stdout.decode(errors="replace")
if run.returncode != 0x41:
    raise SystemExit(f"Hard-error text PE failed with Unix status 0x{run.returncode & 0xff:02x}")
records = [line.split("report_hard_error_string ", 1)[1]
           for line in output.splitlines() if "report_hard_error_string " in line]
expected = ["caption: cr-probe caption", "text: first line \u00e9", "text: second line"]
if records[:3] != expected:
    raise SystemExit(f"Service notification was not reported; expected {expected}, got {records}")
if len(records) != 5 or not all("<invalid string" in record for record in records[3:]):
    raise SystemExit(f"Unexpected handling of unreadable or unrelated parameters: {records[3:]}")
print("PASS: service-notification caption and text reported; unreadable strings "
      "rejected; unrelated hard errors not decoded")
