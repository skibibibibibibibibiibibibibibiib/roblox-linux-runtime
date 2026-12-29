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
    ucrt = subprocess.run(
        [wine, str(root / "build/windows-ucrt-runtime-probe.exe")],
        cwd=root / "build", env=env, timeout=120)
    if ucrt.returncode != (0x5C21 & 0xff):
        raise SystemExit(
            "UCRT import probe failed; expected the malloc/memcpy/strlen/free "
            f"success sentinel, got Unix status {ucrt.returncode}")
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
    memory = subprocess.run(
        [wine, str(root / "build/windows-memory-decommit-probe.exe")],
        cwd=root / "build", env=env, timeout=120)
    if memory.returncode != (0x52A1 & 0xff):
        raise SystemExit(
            "Memory decommit/recommit probe failed; expected the documented "+
            f"protection sentinel, got Unix status {memory.returncode}")
    handshake_env = dict(env)
    parent_path = root / "build/windows-startup-handshake-parent.exe"
    child_path = root / "build/windows-startup-handshake-child.exe"
    handshake_env["CR_PLAYER_EXE"] = (
        "Z:" + str(parent_path).replace("/", "\\"))
    handshake_env["CR_STARTUP_HANDSHAKE_CHILD"] = (
        "Z:" + str(child_path).replace("/", "\\"))
    handshake = subprocess.run(
        [wine, str(root / "build/process-status.exe")],
        cwd=root / "build", env=handshake_env, timeout=120,
        capture_output=True, text=True)
    handshake_status = re.search(
        r"windows_exit_code=0x([0-9a-fA-F]{8})", handshake.stdout)
    if handshake.returncode or "created_pid=0x" not in handshake.stdout or \
            not handshake_status or int(handshake_status.group(1), 16) != 0x53A1:
        observed = handshake_status.group(1).lower() if handshake_status else "missing"
        created = "yes" if "created_pid=0x" in handshake.stdout else "no"
        raise SystemExit(
            "Ordinary parent/child startup signal failed; expected Windows "
            f"0x000053a1, got {observed}; child creation observed={created}; "
            f"helper Unix status={handshake.returncode}")
    registry = subprocess.run(
        [wine, str(root / "build/windows-registry-metadata-probe.exe")],
        cwd=root / "build", env=env, timeout=120)
    if registry.returncode != (0x51B0 & 0xff):
        raise SystemExit(
            "Registry metadata PE failed; expected the success sentinel "
            f"but observed Unix status {registry.returncode}")
    registry_attach = subprocess.run(
        [wine, str(root / "build/windows-registry-metadata-attach.exe")],
        cwd=root / "build", env=env, timeout=120)
    if registry_attach.returncode != (0x51B2 & 0xff):
        raise SystemExit(
            "Registry DLL-attach probe failed; expected the success sentinel "
            f"but observed Unix status {registry_attach.returncode}")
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
    print(f"PASS: ordinary PE entry point ran; FlsGetValue2 export {export}; "
          f"last error {last_error}; ordinary FLS operations passed; "
          "UCRT malloc/memcpy/strlen/free imports passed; "
          f"DLL-attach lookup completed with export {attach_observation}; "
          "memory decommit/recommit protection, ordinary child-process "
          "named-event startup handshake and registry key "
          "open/create/metadata/close and missing-key probes passed "
          "without reading values")
    print(f"NtRaiseHardError returned 0x{status.group(1).lower()}")
