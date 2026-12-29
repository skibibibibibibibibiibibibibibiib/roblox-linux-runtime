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
    r'^([0-9a-f]{4}):(?:trace:relay:)?\x01?(Call|Ret)\s+'
    r'(?:[A-Za-z0-9_]+\.)?([A-Za-z0-9_]+)\(', re.IGNORECASE)
RELAY_LIST_METADATA_RE = re.compile(
    r'^([0-9a-f]{4}):trace:relay:load_list\b', re.IGNORECASE)
RELAY_RETURN_VALUE_RE = re.compile(r'\bretval=([0-9a-fA-F]+)\b', re.IGNORECASE)
OMITTED_SUMMARY_RE = re.compile(
    r":record:omitted-summary phase=(outer_attach_before_winsta|inside_winsta_attach|"
    r"outer_attach_after_winsta) relay=(\d+) other=(\d+)$", re.IGNORECASE)
PROFILE_CATEGORIES = {
    "getmodulehandleex": {
        "module-handle": ("GetModuleHandleExW", "GetLastError"),
    },
    "loadlibraryex": {
        "module-loading": ("LoadLibraryExW", "GetLastError"),
    },
    "fls-value2": {
        "fls-value2": ("FlsGetValue2",),
    },
    "historical": {
        "module-resolution": ("GetProcAddress",),
        "memory-protection": ("VirtualProtect", "NtProtectVirtualMemory"),
        "fls": ("FlsAlloc", "FlsSetValue", "FlsGetValue", "FlsFree"),
    },
    "memory": {
        "module-resolution": ("GetProcAddress",),
        "memory-protection": ("VirtualProtect", "NtProtectVirtualMemory"),
        "fls": ("FlsAlloc", "FlsSetValue", "FlsGetValue", "FlsFree"),
        "heap-and-virtual-memory": (
            "GetProcessHeap", "HeapAlloc", "HeapReAlloc", "HeapFree",
            "VirtualAlloc", "VirtualFree", "VirtualQuery",
        ),
    },
    "runtime": {
        "module-resolution": ("GetProcAddress",),
        "memory-protection": ("VirtualProtect", "NtProtectVirtualMemory"),
        "fls": ("FlsAlloc", "FlsSetValue", "FlsGetValue", "FlsFree"),
        "heap-and-virtual-memory": (
            "GetProcessHeap", "HeapAlloc", "HeapReAlloc", "HeapFree",
            "VirtualAlloc", "VirtualFree", "VirtualQuery",
        ),
        "locale-and-text": (
            "LCMapStringEx", "MultiByteToWideChar", "WideCharToMultiByte",
            "GetLocaleInfoEx",
        ),
        "synchronization": (
            "InitializeCriticalSectionEx", "EnterCriticalSection",
            "LeaveCriticalSection", "DeleteCriticalSection",
            "TryEnterCriticalSection", "InitOnceExecuteOnce",
            "AcquireSRWLockExclusive", "ReleaseSRWLockExclusive",
            "WaitOnAddress", "WakeByAddressSingle",
        ),
    },
}
PROFILE_CATEGORIES["filesystem-metadata"] = {
    **PROFILE_CATEGORIES["runtime"],
    "filesystem-metadata": (
        "CreateFileW", "GetFileAttributesW", "GetFileAttributesExW",
        "FindFirstFileW", "FindFirstFileExW", "FindNextFileW", "FindClose",
        "GetFileInformationByHandle", "GetFileInformationByHandleEx", "GetFileSizeEx",
    ),
}
PROFILE_CATEGORIES["registry-metadata"] = {
    "registry-metadata": (
        "RegOpenKeyW", "RegOpenKeyExW", "RegCreateKeyW", "RegCreateKeyExW",
        "RegQueryInfoKeyW", "RegCloseKey",
    ),
}
SAFE_RESULT_EXPORTS = {
    "FlsGetValue2", "GetModuleHandleExW", "LoadLibraryExW", "GetLastError",
    "HeapFree", "CreateFileW", "GetFileAttributesW", "GetFileAttributesExW",
    "FindFirstFileW", "FindFirstFileExW", "FindNextFileW", "FindClose",
    "GetFileInformationByHandle", "GetFileInformationByHandleEx", "GetFileSizeEx",
    "RegOpenKeyW", "RegOpenKeyExW", "RegCreateKeyW", "RegCreateKeyExW",
    "RegQueryInfoKeyW", "RegCloseKey",
}
BOOL_RESULT_EXPORTS = {
    "HeapFree", "GetModuleHandleExW", "GetFileAttributesExW", "FindNextFileW", "FindClose",
    "GetFileInformationByHandle", "GetFileInformationByHandleEx", "GetFileSizeEx",
}
HANDLE_RESULT_EXPORTS = {"CreateFileW", "FindFirstFileW", "FindFirstFileExW"}
ATTRIBUTE_RESULT_EXPORTS = {"GetFileAttributesW"}
STATUS_RESULT_EXPORTS = {
    "RegOpenKeyW", "RegOpenKeyExW", "RegCreateKeyW", "RegCreateKeyExW",
    "RegQueryInfoKeyW", "RegCloseKey",
}
DWORD_RESULT_EXPORTS = {"GetLastError"}
POINTER_RESULT_EXPORTS = {"FlsGetValue2", "LoadLibraryExW"}
NOT_IN_SCOPE = (
    "module inventory and unselected module names/paths",
    "environment and process-identity APIs",
    "network, authentication, cryptography and debug/security APIs",
    "system-module information and protected decisions",
)


def profile_exports(profile):
    if profile not in PROFILE_CATEGORIES:
        raise ValueError(f"unknown relay profile: {profile}")
    return tuple(dict.fromkeys(
        export for exports in PROFILE_CATEGORIES[profile].values() for export in exports
    ))


def render_relay_include(profile):
    """Return a Wine RelayInclude list limited to ordinary API categories."""
    exports = profile_exports(profile)
    entries = []
    for export in exports:
        modules = (
            ("kernelbase",) if export == "FlsGetValue2" else
            ("ntdll",) if export == "NtProtectVirtualMemory" else
            ("advapi32",) if export in STATUS_RESULT_EXPORTS else
            ("kernel32", "kernelbase")
        )
        entries.extend(f"{module}.{export}" for module in modules)
    return ";".join(entries)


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


def _safe_result_label(api, line):
    """Read only a normalized result class or reduce a legacy scalar safely."""
    label = re.search(
        r'\bresult=(true|false|other|unreported|null|non-null|handle-present|invalid-handle|'
        r'attributes-present|attributes-unavailable|status-success|'
        r'status-0x[0-9a-f]{8}|last-error-none|last-error-0x[0-9a-f]{8}|omitted)\b',
        line, re.IGNORECASE)
    if label:
        return label.group(1).lower()
    match = RELAY_RETURN_VALUE_RE.search(line)
    if not match:
        return "unreported"
    value = int(match.group(1), 16)
    if api == "FlsGetValue2":
        return "null" if value == 0 else "non-null"
    if api in BOOL_RESULT_EXPORTS:
        if value == 0:
            return "false"
        if value == 1:
            return "true"
        return "other"
    if api in POINTER_RESULT_EXPORTS:
        return "null" if value == 0 else "non-null"
    if api in HANDLE_RESULT_EXPORTS:
        return "invalid-handle" if value in (0xffffffff, 0xffffffffffffffff) else "handle-present"
    if api in ATTRIBUTE_RESULT_EXPORTS:
        invalid_values = (0xffffffff, 0xffffffffffffffff)
        return "attributes-unavailable" if value in invalid_values else "attributes-present"
    if api in STATUS_RESULT_EXPORTS:
        value &= 0xffffffff
        return "status-success" if value == 0 else f"status-0x{value:08x}"
    if api in DWORD_RESULT_EXPORTS:
        return "last-error-none" if value == 0 else f"last-error-0x{value & 0xffffffff:08x}"
    return "omitted"


def _record_class(line):
    if ":trace:module:LdrAddRefDll" in line:
        return "loader_bookkeeping"
    if ":trace:seh:" in line:
        return "seh_diagnostics"
    if ":record:stub-notice" in line:
        return "stub_notices"
    if re.search(r":fixme:[A-Za-z0-9_]+:NtRaiseHardError\b", line, re.IGNORECASE):
        return "stub_notices"
    if ":record:payload-omitted" in line or ":record:loader-attach-omitted" in line:
        return "redacted_records"
    if ":trace:module:MODULE_InitDLL" in line:
        return "loader_callback_records"
    return "other_safe_records"


def _not_in_scope(profile):
    categories = list(NOT_IN_SCOPE)
    if profile == "filesystem-metadata":
        categories.insert(1, "file contents and read/write APIs")
    else:
        categories.insert(1, "file and directory APIs")
    if profile == "registry-metadata":
        categories.insert(2, "registry values and security/access-control APIs")
    else:
        categories.insert(2, "registry APIs")
    return categories


def summarize_trace(text, profile="historical"):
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
                   if (match := THREAD_RE.match(line)) and match.group(1).lower() == thread
                   and not OMITTED_SUMMARY_RE.search(line)]
    exports = profile_exports(profile)
    phases = {
        "outer_attach_before_winsta": {},
        "inside_winsta_attach": {},
        "outer_attach_after_winsta": {},
    }
    filter_metadata = {
        "outer_attach_before_winsta": 0,
        "inside_winsta_attach": 0,
        "outer_attach_after_winsta": 0,
    }
    safe_results = {
        "outer_attach_before_winsta": {},
        "inside_winsta_attach": {},
        "outer_attach_after_winsta": {},
    }
    other_records = {}
    omitted_records = {
        phase: {"relay_records": 0, "other_target_thread_records": 0}
        for phase in ("outer_attach_before_winsta", "inside_winsta_attach",
                      "outer_attach_after_winsta")
    }
    for line in lines:
        record_thread = THREAD_RE.match(line)
        omitted = OMITTED_SUMMARY_RE.search(line)
        if record_thread and record_thread.group(1).lower() == thread and omitted:
            omitted_records[omitted.group(1).lower()]["relay_records"] += int(omitted.group(2))
            omitted_records[omitted.group(1).lower()]["other_target_thread_records"] += int(
                omitted.group(3))
    for index, line in enumerate(lines[player_start:winsta_end + 1], start=player_start):
        metadata = RELAY_LIST_METADATA_RE.match(line)
        if metadata and metadata.group(1).lower() == thread:
            phase = "inside_winsta_attach" if index >= winsta_start else "outer_attach_before_winsta"
            filter_metadata[phase] += 1
        match = RELAY_EXPORT_RE.match(line)
        if match and match.group(1).lower() == thread:
            api = next((name for name in exports if name.lower() == match.group(3).lower()), None)
            if not api:
                continue
            phase = "inside_winsta_attach" if index >= winsta_start else "outer_attach_before_winsta"
            counts = phases[phase].setdefault(api, {"calls": 0, "returns": 0})
            direction = "calls" if match.group(2).lower() == "call" else "returns"
            counts[direction] += 1
            if api in SAFE_RESULT_EXPORTS and direction == "returns":
                result = _safe_result_label(api, line)
                results = safe_results[phase].setdefault(api, {})
                results[result] = results.get(result, 0) + 1
    for line in thread_tail:
        metadata = RELAY_LIST_METADATA_RE.match(line)
        if metadata and metadata.group(1).lower() == thread:
            filter_metadata["outer_attach_after_winsta"] += 1
        match = RELAY_EXPORT_RE.match(line)
        if match and match.group(1).lower() == thread:
            api = next((name for name in exports if name.lower() == match.group(3).lower()), None)
            if not api:
                continue
            counts = phases["outer_attach_after_winsta"].setdefault(
                api, {"calls": 0, "returns": 0})
            direction = "calls" if match.group(2).lower() == "call" else "returns"
            counts[direction] += 1
            if api in SAFE_RESULT_EXPORTS and direction == "returns":
                result = _safe_result_label(api, line)
                results = safe_results["outer_attach_after_winsta"].setdefault(api, {})
                results[result] = results.get(result, 0) + 1
        elif line.startswith(thread + ":"):
            record_class = _record_class(line)
            other_records[record_class] = other_records.get(record_class, 0) + 1
    observed_after = sorted(phases["outer_attach_after_winsta"])
    observed_by_category = {
        category: [api for api in allowed if api in phases["outer_attach_after_winsta"]]
        for category, allowed in PROFILE_CATEGORIES[profile].items()
    }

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
        "relay_profile": profile,
        "allowlisted_ordinary_categories": list(PROFILE_CATEGORIES[profile]),
        "ordinary_relay_events_by_attach_phase": phases,
        "safe_results_by_attach_phase": safe_results,
        "other_target_thread_record_classes_after_winsta": other_records,
        "sanitizer_omission_counts_by_attach_phase": omitted_records,
        "relay_filter_metadata_records_by_attach_phase": filter_metadata,
        "observed_ordinary_exports_after_winsta_end": observed_after,
        "observed_exports_by_category": observed_by_category,
        "not_in_scope_categories": _not_in_scope(profile),
        "phase_scope_note": (
            "Events are attributed to the target thread and outer attach interval; "
            "caller-module attribution is not available."
        ),
    }


def compare(baseline_summary, traces, profile="historical"):
    baseline = read_exit_status(baseline_summary)
    results = []
    for name, summary_path, log_path in traces:
        status = read_exit_status(summary_path)
        detail = summarize_trace(Path(log_path).read_text(errors="replace"), profile)
        results.append({
            "name": name,
            "windows_exit_code": status,
            "baseline_status_preserved": status == baseline,
            **detail,
        })
    return {"baseline_windows_exit_code": baseline, "traces": results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline-summary", type=Path)
    parser.add_argument("--profile", choices=tuple(PROFILE_CATEGORIES), default="historical")
    parser.add_argument(
        "--show-relay-include", choices=tuple(PROFILE_CATEGORIES),
        help="print a safe RelayInclude list for one allowlist profile and exit",
    )
    parser.add_argument(
        "--trace", nargs=3, action="append",
        metavar=("NAME", "SUMMARY_JSON", "SANITIZED_LOG"),
        help="compare one diagnostic trace with the light baseline; repeat as needed",
    )
    args = parser.parse_args()
    if args.show_relay_include:
        print(render_relay_include(args.show_relay_include))
        return
    if args.baseline_summary is None or not args.trace:
        parser.error("--baseline-summary and at least one --trace are required")
    try:
        result = compare(args.baseline_summary, args.trace, args.profile)
    except (OSError, ValueError, json.JSONDecodeError) as error:
        parser.error(str(error))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
