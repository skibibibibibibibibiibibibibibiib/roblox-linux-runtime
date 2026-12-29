"""Run the ordinary PE GetModuleHandleExW behavior control under Wine."""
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
target = root / "build/windows-getmodulehandleex-probe.exe"

external_prefix = os.environ.get("WINEPREFIX")
temporary = None
if external_prefix:
    prefix = Path(external_prefix).resolve()
else:
    temporary = tempfile.TemporaryDirectory(prefix="cr-module-handle-")
    prefix = Path(temporary.name) / "prefix"

env = dict(os.environ, WINEPREFIX=str(prefix), WINEDEBUG="-all")
relay_include = compare_attach_gap.render_relay_include("getmodulehandleex")
configured = subprocess.run(
    [wine, "reg", "add", r"HKCU\Software\Wine\Debug", "/v", "RelayInclude",
     "/t", "REG_SZ", "/d", relay_include, "/f"],
    cwd=target.parent, env=env, timeout=120,
    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
if configured.returncode:
    if temporary:
        temporary.cleanup()
    raise SystemExit("Could not configure the narrow loader API Relay filter.")

traced_env = dict(env, WINEDEBUG="+relay")
run = subprocess.run(
    [wine, str(target)], cwd=target.parent, env=traced_env, timeout=120,
    capture_output=True, text=True, errors="replace")
raw = run.stdout + "\n" + run.stderr
calls = [match for line in raw.splitlines()
         if (match := player_trace.RELAY_RECORD_RE.match(line)) and
         match.group("kind").lower() == "call" and
         match.group("export").rsplit(".", 1)[-1].lower() == "getmodulehandleexw"]
if calls:
    safe = player_trace.sanitize_trace_log(
        raw, calls[0].group("thread"), "getmodulehandleex")
else:
    safe = ""
if temporary:
    temporary.cleanup()
if run.returncode != 0x61:
    raise SystemExit(
        "GetModuleHandleExW PE failed; expected the documented loader "
        f"behavior sentinel 0x61, got Unix status 0x{run.returncode & 0xff:02x}")
if len(calls) < 5 or "result=false" not in safe or \
        "last-error-0x0000007e" not in safe or \
        "module-argument=address" not in safe or \
        "module-argument=null" not in safe or \
        "kernel32.dll" in safe or "cr-getmodule-missing.dll" in safe or \
        any(value in safe for value in (
            "0000000011111111", "0000000022222222", "0000000033333333")):
    raise SystemExit("GetModuleHandleExW result trace did not match the redacted PE cases.")
print("PASS: GetModuleHandleExW name/refcount, null-name, FROM_ADDRESS, "
      "failure output and last-error 0x7e; safe Relay captured flags and "
      "BOOL results without module names or pointers")
