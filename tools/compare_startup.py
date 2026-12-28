"""Summarize two local startup records without exporting paths or log text."""
import argparse
import hashlib
import json
from pathlib import Path
import re

STAGES = {"wineboot", "installer", "player", "player-status"}


def summarize(path):
    data = json.loads(path.read_text())
    status = data.get("windows_exit_code")
    if not isinstance(status, str) or not re.fullmatch(r"0x[0-9a-fA-F]{8}", status):
        status = None
    stages = []
    for stage in data.get("stages", []):
        if not isinstance(stage, dict) or stage.get("stage") not in STAGES:
            continue
        code = stage.get("exit_code")
        timeout = stage.get("timed_out")
        stages.append({"stage": stage["stage"],
                       "exit_code": code if type(code) is int else None,
                       "timed_out": timeout if type(timeout) is bool else None})
    return {"windows_exit_code": status.lower() if status else None, "stages": stages}


def digest(path):
    result = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            result.update(chunk)
    return result.digest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline-summary", type=Path, required=True)
    parser.add_argument("--bridge-summary", type=Path, required=True)
    parser.add_argument("--baseline-player", type=Path)
    parser.add_argument("--bridge-player", type=Path)
    parser.add_argument("--bridge-log", type=Path)
    parser.add_argument("--dxvk-log-dir", type=Path)
    args = parser.parse_args()
    if bool(args.baseline_player) != bool(args.bridge_player):
        parser.error("provide both Player paths or neither")
    baseline = summarize(args.baseline_summary)
    bridge = summarize(args.bridge_summary)
    a, b = baseline["windows_exit_code"], bridge["windows_exit_code"]
    result = {"baseline": baseline, "bridge": bridge,
              "same_windows_exit_code": a == b if a and b else None,
              "identical_player_files": None,
              "bridge_session_opens": None, "bridge_dispatches": None,
              "dxvk_log_files": None}
    if args.baseline_player:
        result["identical_player_files"] = digest(args.baseline_player) == digest(args.bridge_player)
    if args.bridge_log:
        lines = args.bridge_log.read_text(errors="replace").splitlines()
        if any(re.match(r"ready port=\d+", line) for line in lines):
            result["bridge_session_opens"] = sum(line.startswith("session-open ") for line in lines)
            result["bridge_dispatches"] = sum(line.startswith("call session=") for line in lines)
    if args.dxvk_log_dir:
        if not args.dxvk_log_dir.is_dir():
            parser.error("DXVK log directory does not exist")
        result["dxvk_log_files"] = sum(p.is_file() for p in args.dxvk_log_dir.glob("*.log"))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
