"""Collect scoped Wine loader and exception traces for an unmodified Player."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

try:
    from compare_attach_gap import profile_exports
except ImportError:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from compare_attach_gap import profile_exports


RELAY_RECORD_RE = re.compile(
    r'^(?P<thread>[0-9a-f]{4}):(?:trace:relay:)?\x01?'
    r'(?P<kind>Call|Ret)\s+(?P<export>(?:[A-Za-z0-9_]+\.)?[A-Za-z0-9_]+)\('
    r'(?P<arguments>.*)$', re.IGNORECASE)
RELAY_RETURN_VALUE_RE = re.compile(r'\bretval=([0-9a-fA-F]+)\b', re.IGNORECASE)
BOOL_RETURN_EXPORTS = {
    "flsfree", "flssetvalue", "getmodulehandleexw", "heapfree", "virtualprotect",
    "findclose", "findnextfilew", "getfileattributesexw",
    "getfileinformationbyhandle", "getfileinformationbyhandleex", "getfilesizeex",
}
HANDLE_RETURN_EXPORTS = {"createfilew", "findfirstfilew", "findfirstfileexw"}
ATTRIBUTE_RETURN_EXPORTS = {"getfileattributesw"}
POINTER_RETURN_EXPORTS = {"flsgetvalue2", "loadlibraryexw"}
DWORD_RETURN_EXPORTS = {"getlasterror"}
STATUS_RETURN_EXPORTS = {
    "regclosekey", "regcreatekeyw", "regcreatekeyexw", "regopenkeyw",
    "regopenkeyexw", "regqueryinfokeyw",
}
TARGET_ATTACH_MODULES = {"robloxplayerbeta.dll", "winsta.dll"}
CRT_RUNTIME_MODULES = {
    "msvcrt.dll", "ucrtbase.dll", "vcruntime140.dll", "vcruntime140_1.dll",
    "msvcp140.dll", "msvcp140_1.dll", "msvcp140_2.dll",
    "msvcp140_atomic_wait.dll", "concrt140.dll",
}
CRT_MODULE_RE = re.compile(r"[a-z0-9_.-]+\.dll$", re.IGNORECASE)


def c_runtime_module_names(paths):
    """Return only allowlisted Microsoft C/C++ runtime DLL basenames."""
    result = set()
    for path in paths:
        name = re.split(r"[\\/]+", str(path))[-1].lower()
        if not CRT_MODULE_RE.fullmatch(name):
            continue
        if name in CRT_RUNTIME_MODULES or name.startswith("api-ms-win-crt-"):
            result.add(name)
    return sorted(result)


def c_runtime_missing_modules(raw, target_thread):
    """Extract missing names only when they belong to the CRT allowlist."""
    if not target_thread:
        return []
    result = set()
    for line in raw.splitlines():
        thread = re.match(r"^([0-9a-f]{4}):", line, re.IGNORECASE)
        if not thread or thread.group(1).lower() != target_thread.lower():
            continue
        if ":err:module:" not in line.lower():
            continue
        candidates = re.findall(r"[A-Za-z0-9_.-]+\.dll", line, re.IGNORECASE)
        result.update(c_runtime_module_names(candidates))
    return sorted(result)


def redact(text, paths):
    """Retain the compatibility helper used by startup comparison tests."""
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


def _relay_result(export, line):
    name = export.rsplit(".", 1)[-1].lower()
    match = RELAY_RETURN_VALUE_RE.search(line)
    if not match:
        return "unreported"
    value = int(match.group(1), 16)
    if name in BOOL_RETURN_EXPORTS:
        if value == 0:
            return "false"
        if value == 1:
            return "true"
        return "other"
    if name in HANDLE_RETURN_EXPORTS:
        invalid_values = {0xffffffff, 0xffffffffffffffff}
        return "invalid-handle" if value in invalid_values else "handle-present"
    if name in ATTRIBUTE_RETURN_EXPORTS:
        invalid_values = {0xffffffff, 0xffffffffffffffff}
        return "attributes-unavailable" if value in invalid_values else "attributes-present"
    if name in POINTER_RETURN_EXPORTS:
        return "null" if value == 0 else "non-null"
    if name in DWORD_RETURN_EXPORTS:
        value &= 0xffffffff
        return "last-error-none" if value == 0 else f"last-error-0x{value:08x}"
    if name in STATUS_RETURN_EXPORTS:
        value &= 0xffffffff
        return "status-success" if value == 0 else f"status-0x{value:08x}"
    return "omitted"


def _relay_safe_arguments(export, line):
    """Reduce selected loader arguments to flags and non-identifying kinds."""
    name = export.rsplit(".", 1)[-1].lower()

    def argument_kind(value):
        value = value.strip()
        if value.upper() in ("NULL", "0", "0X0") or \
                re.fullmatch(r"0{1,16}", value, re.IGNORECASE):
            return "null"
        if value.startswith(('L"', '"')):
            return "module-name"
        return "non-null-value"

    if name == "getmodulehandleexw":
        match = re.search(
            r'\(\s*(?:0x)?([0-9a-f]{1,16})\s*,\s*(L"(?:[^"\\\\]|\\\\.)*"|[^,]+?)\s*,',
            line, re.IGNORECASE)
        if not match:
            return "flags=unparsed;module-argument=unparsed;output-pointer=omitted"
        flags = int(match.group(1), 16) & 0xffffffff
        module_kind = "address" if flags & 0x4 else argument_kind(match.group(2))
        return (f"flags=0x{flags:08x};module-argument={module_kind};"
                "output-pointer=omitted")

    if name == "loadlibraryexw":
        match = re.search(
            r'\(\s*(L"(?:[^"\\\\]|\\\\.)*"|[^,]+?)\s*,\s*([^,]+?)\s*,\s*(?:0x)?([0-9a-f]{1,16})\s*\)',
            line, re.IGNORECASE)
        if not match:
            return "flags=unparsed;module-argument=unparsed;file-handle=unparsed"
        flags = int(match.group(3), 16) & 0xffffffff
        return (f"flags=0x{flags:08x};module-argument={argument_kind(match.group(1))};"
                f"file-handle={argument_kind(match.group(2))}")
    return "<arguments omitted>"


def attach_start_pattern(module_name):
    return re.compile(
        r'^([0-9a-f]{4}):trace:module:process_attach\s+'
        r'\(L"' + re.escape(module_name) + r'".*\)\s+- START$',
        re.IGNORECASE | re.MULTILINE,
    )


def sanitize_trace_log(raw, target_thread, relay_profile="historical"):
    """Keep scoped attach events and allowlisted APIs; omit raw payloads and other exports."""
    safe_thread = "0001"
    output = []
    allowlisted = {name.lower() for name in profile_exports(relay_profile)}
    omitted = {
        phase: {"relay": 0, "other": 0} for phase in (
            "outer_attach_before_winsta", "inside_winsta_attach",
            "outer_attach_after_winsta")
    }
    phase = "outer_attach_before_winsta"
    pending_last_error_api = None
    getlasterror_return_pending = False
    for line in raw.splitlines():
        if re.match(r'^windows_exit_code=0x[0-9a-fA-F]{8}$', line):
            output.append(line.lower())
            continue
        thread_match = re.match(r'^([0-9a-f]{4}):', line, re.IGNORECASE)
        if not thread_match or not target_thread or \
                thread_match.group(1).lower() != target_thread.lower():
            continue
        relay = RELAY_RECORD_RE.match(line)
        if relay:
            export = relay.group("export")
            export_name = export.rsplit(".", 1)[-1].lower()
            if export_name not in allowlisted:
                omitted[phase]["relay"] += 1
                continue
            if relay.group("kind").lower() == "call":
                if export_name == "getlasterror":
                    if not pending_last_error_api:
                        omitted[phase]["relay"] += 1
                        continue
                    error_after = pending_last_error_api
                    pending_last_error_api = None
                    getlasterror_return_pending = True
                    output.append(
                        f"{safe_thread}:trace:relay:Call {export}"
                        f"(next-selected-after={error_after})")
                    continue
                elif export_name in ("getmodulehandleexw", "loadlibraryexw"):
                    pending_last_error_api = None
                    getlasterror_return_pending = False
                output.append(
                    f"{safe_thread}:trace:relay:Call {export}"
                    f"({_relay_safe_arguments(export, line)})")
            else:
                if export_name == "getlasterror" and not getlasterror_return_pending:
                    omitted[phase]["relay"] += 1
                    continue
                result = _relay_result(export, line)
                output.append(
                    f"{safe_thread}:trace:relay:Ret {export}() result={result}")
                if export_name == "getmodulehandleexw" and result == "false":
                    pending_last_error_api = "GetModuleHandleExW"
                elif export_name == "loadlibraryexw" and result == "null":
                    pending_last_error_api = "LoadLibraryExW"
                elif export_name == "getlasterror":
                    getlasterror_return_pending = False
            continue
        if re.match(r'^[0-9a-f]{4}:trace:relay:load_list\b', line, re.IGNORECASE):
            continue
        attach = re.match(
            r'^[0-9a-f]{4}:trace:module:process_attach\s+'
            r'\(L"([^"]+)".*\)\s+-\s+(START|END)$', line, re.IGNORECASE)
        if attach:
            module = attach.group(1).rsplit("\\", 1)[-1].lower()
            if module in TARGET_ATTACH_MODULES:
                safe_name = "RobloxPlayerBeta.dll" if module == "robloxplayerbeta.dll" else "winsta.dll"
                output.append(
                    f'{safe_thread}:trace:module:process_attach '
                    f'(L"{safe_name}",0) - {attach.group(2).upper()}')
            else:
                output.append(f"{safe_thread}:record:loader-attach-omitted")
            if module == "winsta.dll" and attach.group(2).upper() == "START":
                phase = "inside_winsta_attach"
            elif module == "winsta.dll" and attach.group(2).upper() == "END":
                phase = "outer_attach_after_winsta"
            continue
        module_call = re.match(
            r'^[0-9a-f]{4}:trace:module:MODULE_InitDLL\s+'
            r'\(.*?L"([^"]+)"\s*,\s*PROCESS_ATTACH,.*\)\s+- CALL$',
            line, re.IGNORECASE)
        if module_call:
            module = module_call.group(1).rsplit("\\", 1)[-1].lower()
            safe_name = (
                "RobloxPlayerBeta.dll" if module == "robloxplayerbeta.dll" else
                "winsta.dll" if module == "winsta.dll" else "[other]"
            )
            output.append(
                f'{safe_thread}:trace:module:MODULE_InitDLL '
                f'(0 L"{safe_name}",PROCESS_ATTACH,0) - CALL')
            continue
        module_return = re.match(
            r'^[0-9a-f]{4}:trace:module:MODULE_InitDLL\s+'
            r'\(.*?,\s*PROCESS_ATTACH,.*\)\s+- RETURN ([01])$',
            line, re.IGNORECASE)
        if module_return:
            output.append(
                f"{safe_thread}:trace:module:MODULE_InitDLL "
                f"(0,PROCESS_ATTACH,0) - RETURN {module_return.group(1)}")
            continue
        seh = re.match(r'^[0-9a-f]{4}:trace:seh:([A-Za-z0-9_]+)', line, re.IGNORECASE)
        if seh:
            output.append(f"{safe_thread}:trace:seh:{seh.group(1)} <details omitted>")
            continue
        if re.match(r'^[0-9a-f]{4}:fixme:', line, re.IGNORECASE):
            output.append(f"{safe_thread}:record:stub-notice")
            continue
        if re.match(r'^[0-9a-f]{4}:trace:module:LdrAddRefDll\b', line, re.IGNORECASE):
            output.append(f"{safe_thread}:trace:module:LdrAddRefDll <arguments omitted>")
            continue
        omitted[phase]["other"] += 1
    for phase_name, counts in omitted.items():
        if any(counts.values()):
            output.append(
                f"{safe_thread}:record:omitted-summary phase={phase_name} "
                f"relay={counts['relay']} other={counts['other']}")
    return "\n".join(output) + ("\n" if output else "")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wine", type=Path, required=True)
    parser.add_argument("--prefix", type=Path, required=True)
    target_group = parser.add_mutually_exclusive_group(required=True)
    target_group.add_argument("--target", type=Path)
    target_group.add_argument("--player", type=Path, help=argparse.SUPPRESS)
    parser.add_argument("--expected-exit-code", type=lambda value: int(value, 0))
    parser.add_argument("--wine-debug", default="+module,+seh")
    parser.add_argument("--relay-profile", choices=(
        "historical", "memory", "runtime", "filesystem-metadata", "registry-metadata",
        "fls-value2", "getmodulehandleex", "loadlibraryex"),
        default="historical", help="second-layer allowlist for safe Relay records")
    parser.add_argument(
        "--attach-marker-name", default="RobloxPlayerBeta.dll",
        help="safe module name used to identify the target thread's attach marker",
    )
    parser.add_argument("--helper", type=Path, default=Path("build/process-status.exe"))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    target = (args.target or args.player).resolve()
    wine, prefix, helper = (x.resolve() for x in (args.wine, args.prefix, args.helper))
    if not prefix.is_dir() or not (prefix / "system.reg").is_file():
        parser.error("prefix must be an initialized Wine prefix")
    if not target.is_file() or not helper.is_file():
        parser.error("target and process status helper must exist")
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    env = dict(os.environ)
    for key in list(env):
        if key.startswith(("DXVK_", "CR_BRIDGE_")) or key in (
            "WINEDLLOVERRIDES", "VK_ICD_FILENAMES", "VK_DRIVER_FILES"
        ):
            env.pop(key, None)
    env.update(WINEPREFIX=str(prefix), WINELOADER=str(wine),
               WINEDEBUG=args.wine_debug,
               CR_PLAYER_EXE="Z:" + str(target).replace("/", "\\"))
    if "WINESERVER" not in env:
        sibling = wine.with_name("wineserver")
        if sibling.exists():
            env["WINESERVER"] = str(sibling)
    log = output / "wine-loader-seh.log"
    started = time.monotonic()
    run = subprocess.run([str(wine), str(helper)], env=env, stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, timeout=120)
    raw = run.stdout.decode(errors="replace")
    status = re.search(r"windows_exit_code=(0x[0-9a-fA-F]{8})", raw)
    exit_code = int(status.group(1), 16) if status else None
    target_attach = attach_start_pattern(args.attach_marker_name).search(raw)
    target_thread = target_attach.group(1).lower() if target_attach else None
    target_loaded = bool(target_attach)
    load_trace_enabled = "+loaddll" in args.wine_debug.split(",")
    loaded_records = []
    if load_trace_enabled:
        for match in re.finditer(
            r'(?im)^([0-9a-f]{4}):trace:loaddll:[^ ]+ Loaded L"([^"\r\n]+)"', raw):
            loaded_records.append((match.group(1).lower(), match.group(2)))
    thread_modules = {re.split(r"[\\/]+", path)[-1].lower()
                      for thread, path in loaded_records
                      if target_thread and thread == target_thread and
                      re.split(r"[\\/]+", path)[-1].lower().endswith(".dll")}
    core_modules = sorted(thread_modules & {
        "ntdll.dll", "kernelbase.dll", "kernel32.dll", "msvcrt.dll", "ucrtbase.dll"
    }) if load_trace_enabled else None
    c_runtime_modules = c_runtime_module_names(
        path for thread, path in loaded_records
        if target_thread and thread == target_thread
    ) if load_trace_enabled else None
    summary = {
        "helper_exit_code": run.returncode,
        "windows_exit_code": status.group(1).lower() if status else None,
        "windows_process_created": bool(re.search(r"created_pid=0x[0-9a-fA-F]+", raw)),
        "target_name": target.name,
        "target_image_loaded": target_loaded,
        "relay_profile": args.relay_profile,
        "core_runtime_modules": core_modules,
        "c_runtime_modules_on_target_thread": c_runtime_modules,
        "c_runtime_missing_modules_on_target_thread": (
            c_runtime_missing_modules(raw, target_thread) if load_trace_enabled else None
        ),
        "expected_exit_code": (f"0x{args.expected_exit_code:08x}"
                               if args.expected_exit_code is not None else None),
        "expected_exit_code_observed": (exit_code == args.expected_exit_code
                                        if args.expected_exit_code is not None else None),
        "d3d11_loaded": (bool(re.search(r"Loaded .*d3d11\.dll", raw, re.I))
                         if load_trace_enabled else None),
        "dxgi_loaded": (bool(re.search(r"Loaded .*dxgi\.dll", raw, re.I))
                        if load_trace_enabled else None),
        "wine_error_records": len(re.findall(r":err:", raw, re.I)),
        "module_trace_records": len(re.findall(r":trace:module:", raw, re.I)),
        "process_trace_records": len(re.findall(r":trace:process:", raw, re.I)),
        "seh_trace_records": len(re.findall(r":trace:seh:", raw, re.I)),
        "nt_raise_hard_error_stub_observed": bool(
            re.search(r"fixme:ntdll:NtRaiseHardError .*stub", raw, re.I)),
        "fls_get_value2_missing_lookup_observed": bool(re.search(
            r'warn:module:LdrGetProcedureAddress "FlsGetValue2".*not found in L".*kernelbase\.dll"',
            raw, re.I)),
        "elapsed_seconds": round(time.monotonic() - started, 2),
        "log_file": log.name,
    }
    sanitized = sanitize_trace_log(raw, target_thread, args.relay_profile)
    log.write_text(sanitized)
    omission_counts = {
        phase: {"relay_records": 0, "other_target_thread_records": 0}
        for phase in ("outer_attach_before_winsta", "inside_winsta_attach",
                      "outer_attach_after_winsta")
    }
    for phase, relay, other in re.findall(
        r"record:omitted-summary phase=(outer_attach_before_winsta|"
        r"inside_winsta_attach|outer_attach_after_winsta) relay=(\d+) other=(\d+)",
        sanitized):
        omission_counts[phase] = {
            "relay_records": int(relay),
            "other_target_thread_records": int(other),
        }
    summary["sanitizer_omission_counts_by_attach_phase"] = omission_counts
    (output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))
    if run.returncode:
        raise SystemExit(run.returncode)


if __name__ == "__main__":
    main()
