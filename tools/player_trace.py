"""Collect scoped Wine loader and exception traces for an unmodified Player."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import time


def redact(text, paths):
    for path in paths:
        if not path:
            continue
        value = str(path)
        text = text.replace(value, "[local-path]")
        text = text.replace(value.replace("/", "\\"), "[local-path]")
        text = text.replace("Z:" + value.replace("/", "\\"), "Z:[local-path]")
    text = re.sub(r'(?i)Z:\\+[^"\r\n]*', "Z:[local-path]", text)
    text = re.sub(r'(?i)([a-z]:\\+users\\+)[^\\"]+', r"\1[user]", text)
    home = str(Path.home())
    text = text.replace(home, "[home]")
    text = text.replace(home.replace("/", "\\"), "[home]")
    user = re.escape(Path.home().name)
    text = re.sub(rf"(?i)([a-z]:\\users\\){user}(?=\\|[^a-z0-9_]|$)", r"\1[user]", text)
    text = re.sub(r"(?i)(https?://[^\s?\x22]+)\?[^\s\x22]+", r"\1?[redacted]", text)
    text = re.sub(r"(?i)(authorization|cookie|ticket|token|password)(\s*[:=]\s*)[^\s,;]+",
                  r"\1\2[redacted]", text)
    return text


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wine", type=Path, required=True)
    parser.add_argument("--prefix", type=Path, required=True)
    parser.add_argument("--player", type=Path, required=True)
    parser.add_argument("--helper", type=Path, default=Path("build/process-status.exe"))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    wine, prefix, player, helper = (x.resolve() for x in
                                     (args.wine, args.prefix, args.player, args.helper))
    if not prefix.is_dir() or not (prefix / "system.reg").is_file():
        parser.error("prefix must be an initialized Wine prefix")
    if not player.is_file() or not helper.is_file():
        parser.error("Player and process status helper must exist")
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    env = dict(os.environ)
    for key in list(env):
        if key.startswith(("DXVK_", "CR_BRIDGE_")) or key in (
            "WINEDLLOVERRIDES", "VK_ICD_FILENAMES", "VK_DRIVER_FILES"
        ):
            env.pop(key, None)
    env.update(WINEPREFIX=str(prefix), WINELOADER=str(wine),
               WINEDEBUG="+loaddll,+seh",
               CR_PLAYER_EXE="Z:" + str(player).replace("/", "\\"))
    if "WINESERVER" not in env:
        sibling = wine.with_name("wineserver")
        if sibling.exists():
            env["WINESERVER"] = str(sibling)
    log = output / "wine-loader-seh.log"
    started = time.monotonic()
    with log.open("w") as stream:
        run = subprocess.run([str(wine), str(helper)], env=env,
                             stdout=stream, stderr=subprocess.STDOUT, timeout=120)
    raw = log.read_text(errors="replace")
    safe = redact(raw, (prefix, player, helper, output))
    log.write_text(safe)
    status = re.search(r"windows_exit_code=(0x[0-9a-fA-F]{8})", raw)
    summary = {
        "helper_exit_code": run.returncode,
        "windows_exit_code": status.group(1).lower() if status else None,
        "windows_process_created": bool(re.search(r"created_pid=0x[0-9a-fA-F]+", raw)),
        "player_image_loaded": bool(re.search(r"Loaded .*RobloxPlayerBeta\.exe", raw, re.I)),
        "d3d11_loaded": bool(re.search(r"Loaded .*d3d11\.dll", raw, re.I)),
        "dxgi_loaded": bool(re.search(r"Loaded .*dxgi\.dll", raw, re.I)),
        "wine_error_records": len(re.findall(r":err:", raw, re.I)),
        "seh_trace_records": len(re.findall(r":trace:seh:", raw, re.I)),
        "nt_raise_hard_error_stub_observed": bool(
            re.search(r"fixme:ntdll:NtRaiseHardError .*stub", raw, re.I)),
        "elapsed_seconds": round(time.monotonic() - started, 2),
        "log_file": log.name,
    }
    (output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))
    if run.returncode:
        raise SystemExit(run.returncode)


if __name__ == "__main__":
    main()
