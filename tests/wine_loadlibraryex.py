"""Run the ordinary PE LoadLibraryExW behavior control under Wine."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "tools"))
import compare_attach_gap
import player_trace

wine = os.environ.get("WINE") or shutil.which("wine")
if not wine:
    raise SystemExit("Wine not found; set WINE to the runtime under test.")
wine = shutil.which(wine) or str(Path(wine).resolve())
target = root / "build/windows-loadlibraryex-probe.exe"

temporary = tempfile.TemporaryDirectory(prefix="cr-loadlibraryex-")
prefix = Path(temporary.name) / "prefix"
env = dict(os.environ, WINEPREFIX=str(prefix), WINEDEBUG="-all")
relay_include = compare_attach_gap.render_relay_include("loadlibraryex")
configured = subprocess.run(
    [wine, "reg", "add", r"HKCU\Software\Wine\Debug", "/v", "RelayInclude",
     "/t", "REG_SZ", "/d", relay_include, "/f"],
    cwd=target.parent, env=env, timeout=120,
    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
if configured.returncode:
    temporary.cleanup()
    raise SystemExit("Could not configure the narrow LoadLibraryExW Relay filter.")

run = subprocess.run(
    [wine, str(target)], cwd=target.parent,
    env=dict(env, WINEDEBUG="+relay"), timeout=120,
    capture_output=True, text=True, errors="replace")
raw = run.stdout + "\n" + run.stderr
calls = [match for line in raw.splitlines()
         if (match := player_trace.RELAY_RECORD_RE.match(line)) and
         match.group("kind").lower() == "call" and
         match.group("export").rsplit(".", 1)[-1].lower() == "loadlibraryexw"]
if calls:
    safe = player_trace.sanitize_trace_log(
        raw, calls[0].group("thread"), "loadlibraryex")
else:
    safe = ""
temporary.cleanup()

if run.returncode != 0x62:
    raise SystemExit(
        "LoadLibraryExW PE failed; expected the documented loader behavior "
        f"sentinel 0x62, got Unix status 0x{run.returncode & 0xff:02x}")
if len(calls) < 3 or "result=null" not in safe or \
        "last-error-0x0000007e" not in safe or \
        "flags=0x00000800;module-argument=non-null-value;file-handle=null" not in safe or \
        "cr-library-missing.dll" in safe or \
        any(value in safe for value in (
            "0000000000000000", "0000000000000001", "0000000000000002")):
    raise SystemExit("LoadLibraryExW safe Relay result did not match the PE cases:\n" + safe)
print("PASS: LoadLibraryExW normal and SYSTEM32 loads, missing-module error "
      "0x7e; safe Relay captured flags/results and redacted names/handles")
