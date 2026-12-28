"""Run the unchanged Player and an ordinary PE with the same Wine trace setup."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--wine", type=Path, required=True)
parser.add_argument("--prefix", type=Path, required=True)
parser.add_argument("--player", type=Path, required=True)
parser.add_argument("--probe", type=Path, default=Path("build/windows-startup-probe.exe"))
parser.add_argument("--fls-probe", type=Path, default=Path("build/windows-fls-probe.exe"))
parser.add_argument("--helper", type=Path, default=Path("build/process-status.exe"))
parser.add_argument("--wine-debug", default="+module,+seh")
parser.add_argument("--output", type=Path, required=True)
args = parser.parse_args()
wine, prefix, player, probe, fls_probe, helper = (
    item.resolve() for item in
    (args.wine, args.prefix, args.player, args.probe, args.fls_probe, args.helper))
if not (prefix / "system.reg").is_file():
    parser.error("prefix must be initialized")
for path in (wine, player, probe, fls_probe, helper):
    if not path.is_file():
        parser.error(f"required file not found: {path.name}")
output = args.output.resolve()
output.mkdir(parents=True, exist_ok=False)
trace = Path(__file__).with_name("player_trace.py").resolve()


def run_trace(name, target, expected=None):
    command = [sys.executable, str(trace), "--wine", str(wine),
               "--prefix", str(prefix), "--target", str(target),
               "--helper", str(helper), "--wine-debug", args.wine_debug,
               "--output", str(output / name)]
    if expected is not None:
        command.extend(["--expected-exit-code", hex(expected)])
    subprocess.run(command, check=True, stdout=subprocess.DEVNULL)
    return json.loads((output / name / "summary.json").read_text())


player_result = run_trace("player", player)
probe_result = run_trace("ordinary-pe", probe, 0x51A7)
fls_result = run_trace("fls-export-probe", fls_probe)
player_modules = player_result.get("core_runtime_modules")
probe_modules = probe_result.get("core_runtime_modules")
result = {
    "player": player_result,
    "ordinary_pe": probe_result,
    "fls_export_probe": fls_result,
    "player_missing_fls_get_value2_lookup_observed":
        player_result["fls_get_value2_missing_lookup_observed"],
    "ordinary_probe_missing_fls_get_value2_lookup_observed":
        fls_result["fls_get_value2_missing_lookup_observed"],
    "fls_get_value2_export_present": (
        fls_result["windows_exit_code"] in {"0x000051a8", "0x000051a9"}),
    "fls_get_value2_preserved_last_error": (
        True if fls_result["windows_exit_code"] == "0x000051a8" else
        False if fls_result["windows_exit_code"] == "0x000051a9" else None),
    "ordinary_fls_operations_passed": (
        fls_result["windows_exit_code"] in {
            "0x000051a7", "0x000051a8", "0x000051a9"}),
    "common_core_runtime_modules": (
        sorted(set(player_modules) & set(probe_modules))
        if player_modules is not None and probe_modules is not None else None
    ),
    "ordinary_entry_point_confirmed_by_sentinel_exit":
        probe_result["expected_exit_code_observed"] is True,
}
summary_path = output / "comparison.json"
summary_path.write_text(json.dumps(result, indent=2) + "\n")
print(json.dumps(result, indent=2))
if not probe_result["windows_process_created"] or not probe_result["target_image_loaded"]:
    raise SystemExit("ordinary PE process or image load failed")
if not result["ordinary_entry_point_confirmed_by_sentinel_exit"]:
    raise SystemExit("ordinary PE entry-point sentinel was not observed")
if not result["ordinary_fls_operations_passed"]:
    raise SystemExit("ordinary FLS API probe failed")
