"""Collect scoped Wine loader and exception traces for an unmodified Player."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import time


RELAY_RECORD_RE = re.compile(
    r'^(?P<thread>[0-9a-f]{4}):(?:trace:relay:)?\x01?'
    r'(?P<kind>Call|Ret)\s+(?P<export>(?:[A-Za-z0-9_]+\.)?[A-Za-z0-9_]+)\('
    r'(?P<arguments>.*)$', re.IGNORECASE)
RELAY_RETURN_VALUE_RE = re.compile(r'\bretval=([0-9a-fA-F]+)\b', re.IGNORECASE)
BOOL_RETURN_EXPORTS = {
    "flsfree", "flssetvalue", "heapfree", "virtualprotect",
    "findclose", "findnextfilew", "getfileattributesexw",
    "getfileinformationbyhandle", "getfileinformationbyhandleex", "getfilesizeex",
}
HANDLE_RETURN_EXPORTS = {"createfilew", "findfirstfilew", "findfirstfileexw"}
ATTRIBUTE_RETURN_EXPORTS = {"getfileattributesw"}
TARGET_ATTACH_MODULES = {"robloxplayerbeta.dll", "winsta.dll"}
PLAYER_ATTACH_START_RE = re.compile(
    r'^([0-9a-f]{4}):trace:module:process_attach\s+'
    r'\(L"RobloxPlayerBeta\.dll".*\)\s+- START$', re.IGNORECASE | re.MULTILINE)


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
    return "omitted"


def sanitize_trace_log(raw, target_thread):
    """Keep loader boundaries and API names while dropping arguments and inventories."""
    safe_thread = "0001"
    output = []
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
            if relay.group("kind").lower() == "call":
                output.append(
                    f"{safe_thread}:trace:relay:Call {export}(<arguments omitted>)")
            else:
                result = _relay_result(export, line)
                output.append(
                    f"{safe_thread}:trace:relay:Ret {export}() result={result}")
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
        output.append(f"{safe_thread}:record:payload-omitted")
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
    target_attach = PLAYER_ATTACH_START_RE.search(raw)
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
    summary = {
        "helper_exit_code": run.returncode,
        "windows_exit_code": status.group(1).lower() if status else None,
        "windows_process_created": bool(re.search(r"created_pid=0x[0-9a-fA-F]+", raw)),
        "target_name": target.name,
        "target_image_loaded": target_loaded,
        "core_runtime_modules": core_modules,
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
    log.write_text(sanitize_trace_log(raw, target_thread))
    (output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))
    if run.returncode:
        raise SystemExit(run.returncode)


if __name__ == "__main__":
    main()
