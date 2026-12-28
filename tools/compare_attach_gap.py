"""Compare safe attach markers and exit status across existing Wine traces."""
import argparse
import json
from pathlib import Path
import re


THREAD_RE = re.compile(r"^([0-9a-f]{4}):", re.IGNORECASE)
PLAYER_ATTACH_START_RE = re.compile(
    r'^([0-9a-f]{4}):trace:module:process_attach\s+'
    r'\(L"RobloxPlayerBeta\.dll".*\)\s+- START$', re.IGNORECASE)
PROCESS_ATTACH_RE = re.compile(
    r'^([0-9a-f]{4}):trace:module:process_attach\s+'
    r'\(L"(winsta|RobloxPlayerBeta)\.dll".*\)\s+- (START|END)$',
    re.IGNORECASE,
)
MODULE_INIT_CALL_RE = re.compile(
    r'^([0-9a-f]{4}):trace:module:MODULE_InitDLL\s+'
    r'\(.*?L"([^\"]+)"\s*,\s*PROCESS_ATTACH,.*\)\s+- CALL$',
    re.IGNORECASE,
)
MODULE_INIT_RETURN_RE = re.compile(
    r'^([0-9a-f]{4}):trace:module:MODULE_InitDLL\s+'
    r'\(.*?,\s*PROCESS_ATTACH,.*\)\s+- RETURN ([01])$',
    re.IGNORECASE,
)
RELAY_EXPORT_RE = re.compile(
    r'^([0-9a-f]{4}):trace:relay:(?:Call|Ret)\s+'
    r'(?:[A-Za-z0-9_]+\.)?([A-Za-z0-9_]+)\(', re.IGNORECASE)
SAFE_EXPORTS = ("GetProcAddress", "VirtualProtect", "FlsAlloc", "LCMapStringEx")


def read_exit_status(path):
    data = json.loads(Path(path).read_text())
    value = data.get("windows_exit_code")
    if not isinstance(value, str) or not re.fullmatch(r"0x[0-9a-fA-F]{8}", value):
        raise ValueError(f"{path} has no full Windows exit code")
    return value.lower()


def _entry_returns(lines, target_thread, first_index, last_index):
    """Pair Wine MODULE_InitDLL CALL/RETURN records without retaining arguments."""
    pending = []
    returns = {"winsta": None, "robloxplayerbeta": None}
    for line in lines[first_index:last_index + 1]:
        call = MODULE_INIT_CALL_RE.match(line)
        if call and call.group(1).lower() == target_thread:
            module = call.group(2).rsplit("\\", 1)[-1].lower()
            if module.endswith(".dll"):
                module = module[:-4]
            pending.append(module)
            continue
        returned = MODULE_INIT_RETURN_RE.match(line)
        if returned and returned.group(1).lower() == target_thread and pending:
            module = pending.pop()
            if module in returns:
                returns[module] = returned.group(2) == "1"
    return returns


def summarize_trace(text):
    lines = text.splitlines()
    starts = [(index, match.group(1).lower())
              for index, line in enumerate(lines)
              if (match := PLAYER_ATTACH_START_RE.match(line))]
    if not starts:
        raise ValueError("trace has no RobloxPlayerBeta.dll process-attach start marker")
    player_start, thread = starts[0]

    attach_markers = []
    for index, line in enumerate(lines):
        match = PROCESS_ATTACH_RE.match(line)
        if match and match.group(1).lower() == thread and index >= player_start:
            attach_markers.append((index, match.group(2).lower(), match.group(3).upper()))
    winsta_starts = [i for i, module, phase in attach_markers
                     if module == "winsta" and phase == "START"]
    winsta_ends = [i for i, module, phase in attach_markers
                   if module == "winsta" and phase == "END"]
    if not winsta_starts or not winsta_ends:
        raise ValueError("target thread has no complete winsta.dll process-attach marker pair")
    winsta_start = winsta_starts[0]
    winsta_end = next((index for index in winsta_ends if index >= winsta_start), None)
    if winsta_end is None:
        raise ValueError("target thread has no winsta.dll process-attach end marker")

    paired = _entry_returns(lines, thread, player_start, len(lines) - 1)
    player_attach_end = any(module == "robloxplayerbeta" and phase == "END"
                            for _, module, phase in attach_markers)
    thread_tail = [line for line in lines[winsta_end + 1:]
                   if (match := THREAD_RE.match(line)) and match.group(1).lower() == thread]
    selected_after = []
    for api in SAFE_EXPORTS:
        if any((match := RELAY_EXPORT_RE.match(line)) and
               match.group(1).lower() == thread and match.group(2).lower() == api.lower()
               for line in thread_tail):
            selected_after.append(api)

    return {
        "target_thread": thread,
        "player_attach_start_seen": True,
        "winsta_process_attach_end_seen": True,
        "winsta_entry_return_observed": paired["winsta"],
        "player_process_attach_end_seen": player_attach_end,
        "player_entry_return_observed": paired["robloxplayerbeta"],
        "winsta_process_attach_start_line": winsta_start + 1,
        "winsta_process_attach_end_line": winsta_end + 1,
        "target_thread_records_after_winsta_end": len(thread_tail),
        "selected_ordinary_exports_after_winsta_end": selected_after,
        "selected_export_scope": list(SAFE_EXPORTS),
    }


def compare(baseline_summary, traces):
    baseline = read_exit_status(baseline_summary)
    results = []
    for name, summary_path, log_path in traces:
        status = read_exit_status(summary_path)
        detail = summarize_trace(Path(log_path).read_text(errors="replace"))
        results.append({
            "name": name,
            "windows_exit_code": status,
            "baseline_status_preserved": status == baseline,
            **detail,
        })
    return {"baseline_windows_exit_code": baseline, "traces": results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline-summary", type=Path, required=True)
    parser.add_argument(
        "--trace", nargs=3, action="append", required=True,
        metavar=("NAME", "SUMMARY_JSON", "SANITIZED_LOG"),
        help="compare one diagnostic trace with the light baseline; repeat as needed",
    )
    args = parser.parse_args()
    try:
        result = compare(args.baseline_summary, args.trace)
    except (OSError, ValueError, json.JSONDecodeError) as error:
        parser.error(str(error))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
