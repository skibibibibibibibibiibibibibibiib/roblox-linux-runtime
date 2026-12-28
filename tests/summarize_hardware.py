"""Summarize a hardware test's recorded samples without rerunning it."""
import argparse
import collections
import csv
import json
from pathlib import Path
import statistics

parser = argparse.ArgumentParser()
parser.add_argument("directory", type=Path)
args = parser.parse_args()
p = args.directory
rows = list(csv.DictReader((p / "utilization.csv").open()))
cpu = [float(r["app_cpu_percent_one_core"]) for r in rows if r["app_cpu_percent_one_core"]]
gpu = []
for r in rows:
    try:
        parts = r["nvidia_smi_global"].split(",")
        gpu.append([float(x.strip()) for x in parts[2:6]])
    except ValueError:
        pass

def stats(values):
    if not values:
        return None
    return {"mean": round(statistics.mean(values), 2), "max": round(max(values), 2)}

logs = list((p / "dxvk").glob("*.log"))
lines = [line for log in logs for line in log.read_text(errors="replace").splitlines()]
warnings = collections.Counter()
for line in lines:
    if "Unable to determine display refresh rate" in line:
        warnings["display_refresh_unknown"] += 1
    elif "can't trust calibration" in line:
        warnings["qpc_calibration"] += 1
    elif "Failed to parse display metadata" in line:
        warnings["display_metadata"] += 1
    elif line.startswith(("warn:", "err:")):
        warnings["other"] += 1
summary = {
    "sample_count": len(rows),
    "cpu_percent_of_one_core": stats(cpu),
    "gpu_util_percent_system_wide": stats([r[0] for r in gpu]),
    "gpu_memory_util_percent_system_wide": stats([r[1] for r in gpu]),
    "gpu_memory_used_mib_system_wide": stats([r[2] for r in gpu]),
    "gpu_temperature_c": stats([r[3] for r in gpu]),
    "dxvk_device_created": any("Creating device:" in line for line in lines),
    "dxvk_rtx_5070_reported": any("NVIDIA GeForce RTX 5070:" in line for line in lines),
    "dxvk_warnings": dict(warnings),
}
if (p / "window-report.txt").exists():
    summary["window_report"] = dict(line.split("=", 1) for line in
                                     (p / "window-report.txt").read_text().splitlines() if "=" in line)
(p / "benchmark.json").write_text(json.dumps(summary, indent=2) + "\n")
print(json.dumps(summary, indent=2))
