"""Run ordinary x64 startup and FLS probes directly under Wine."""
import os
from pathlib import Path
import re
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
    accepted_fls_statuses = (0x51A7 & 0xff, 0x51A8 & 0xff, 0x51A9 & 0xff)
    if fls.returncode not in accepted_fls_statuses:
        raise SystemExit(f"FLS probe failed with Unix status {fls.returncode}")
    if fls.returncode == (0x51A7 & 0xff):
        export, last_error = "missing", "not observable"
    elif fls.returncode == (0x51A8 & 0xff):
        export, last_error = "present", "preserved"
    else:
        export, last_error = "present", "changed"
    attach = subprocess.run(
        [wine, str(root / "build/windows-fls-attach-probe.exe")],
        cwd=root / "build", env=env, timeout=120)
    accepted_attach_statuses = (0x51B7 & 0xff, 0x51B8 & 0xff)
    if attach.returncode not in accepted_attach_statuses:
        raise SystemExit(
            f"FLS DLL-attach probe failed with Unix status {attach.returncode}")
    attach_observation = (
        "missing (0x51B7 sentinel)" if attach.returncode == (0x51B7 & 0xff)
        else "present (0x51B8 sentinel)")
    harderror = subprocess.run(
        [wine, str(root / "build/windows-harderror-probe.exe")],
        cwd=root / "build", env=env, timeout=120,
        capture_output=True, text=True)
    if harderror.returncode:
        raise SystemExit(
            f"NtRaiseHardError probe exited with Unix status {harderror.returncode}")
    status = re.search(r"NtRaiseHardError=0x([0-9a-fA-F]{8})", harderror.stdout)
    if not status:
        raise SystemExit("NtRaiseHardError probe did not report a status")
    if status.group(1).lower() != "c0000002":
        raise SystemExit(
            "Expected Wine 11.23 STATUS_NOT_IMPLEMENTED (0xc0000002), "
            f"got 0x{status.group(1).lower()}")
    systeminfo = subprocess.run(
        [wine, str(root / "build/windows-systeminfo-probe.exe")],
        cwd=root / "build", env=env, timeout=120,
        capture_output=True, text=True)
    if systeminfo.returncode:
        raise SystemExit(
            "NtQuerySystemInformation probe exited with Unix status "
            f"{systeminfo.returncode}")
    query = re.search(
        r"NtQuerySystemInformation status=0x([0-9a-fA-F]{8}) "
        r"length=0x([0-9a-fA-F]{8})", systeminfo.stdout)
    if not query:
        raise SystemExit("NtQuerySystemInformation probe did not report a status")
    if query.group(1).lower() != "00000000" or int(query.group(2), 16) == 0:
        raise SystemExit(
            "Expected class 0x4d query to return STATUS_SUCCESS and a length, "
            f"got status=0x{query.group(1).lower()} length=0x{query.group(2).lower()}")
    print(f"PASS: ordinary PE entry point ran; FlsGetValue2 export {export}; "
          f"last error {last_error}; ordinary FLS operations passed; "
          f"DLL-attach lookup completed with export {attach_observation}")
    print(f"NtRaiseHardError returned 0x{status.group(1).lower()}")
    print("NtQuerySystemInformation class 0x4d returned "
          f"0x{query.group(1).lower()}, length 0x{query.group(2).lower()}")
