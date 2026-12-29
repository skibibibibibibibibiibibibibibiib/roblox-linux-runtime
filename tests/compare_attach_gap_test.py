"""Verify attach-gap summaries contain only boundary and safe export names."""
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile

project = Path(__file__).resolve().parents[1]
tool = project / "tools/compare_attach_gap.py"
spec = importlib.util.spec_from_file_location("compare_attach_gap", tool)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

trace = """\
0024:trace:module:process_attach (L\"RobloxPlayerBeta.dll\",0000000000000000) - START
0024:trace:module:MODULE_InitDLL (0000000011111111 L\"RobloxPlayerBeta.dll\",PROCESS_ATTACH,0000000000000000) - CALL
0024:trace:relay:load_list L\"RelayInclude\" = L\"private-filter-value\"
0024:trace:relay:\x01Ret kernelbase.VirtualProtect(aaaaaaaa,bbbbbbbb,cccccccc) retval=00000001
0024:trace:module:process_attach (L\"winsta.dll\",0000000000000000) - START
0024:trace:relay:\x01Call kernelbase.EnterCriticalSection(99999999)
0024:trace:module:MODULE_InitDLL (0000000012345678 L\"winsta.dll\",PROCESS_ATTACH,0000000000000000) - CALL
0024:trace:module:MODULE_InitDLL (0000000011112222 L\"kernelbase.dll\",PROCESS_ATTACH,0000000000000000) - CALL
0024:trace:module:MODULE_InitDLL (0000000011112222,PROCESS_ATTACH,0000000000000000) - RETURN 1
0024:trace:module:MODULE_InitDLL (0000000012345678,PROCESS_ATTACH,0000000000000000) - RETURN 1
0024:trace:module:process_attach (L\"winsta.dll\",0000000000000000) - END
0024:Call kernelbase.HeapFree(99999999,aaaaaaaa,bbbbbbbb)
0024:Ret kernelbase.HeapFree() retval=00000001
0030:trace:relay:Ret kernelbase.GetProcAddress(dddddddd,eeeeeeee) retval=ffffffff
0024:trace:seh:handle_syscall_opcode rax 0x1234, rip 0x5678
0024:fixme:ntdll:NtRaiseHardError sanitized fixture marker
"""

detail = module.summarize_trace(trace, "memory")
assert detail["target_thread"] == "0024"
assert detail["winsta_process_attach_end_seen"] is True
assert detail["winsta_entry_return_observed"] is True
assert detail["player_entry_return_observed"] is None
assert detail["player_process_attach_end_seen"] is False
assert detail["target_thread_records_after_winsta_end"] == 4
assert detail["observed_ordinary_exports_after_winsta_end"] == ["HeapFree"]
assert detail["safe_results_by_attach_phase"]["outer_attach_after_winsta"][
    "HeapFree"] == {"true": 1}
assert detail["other_target_thread_record_classes_after_winsta"] == {
    "seh_diagnostics": 1, "stub_notices": 1}
assert detail["ordinary_relay_events_by_attach_phase"]["outer_attach_before_winsta"] == {
    "VirtualProtect": {"calls": 0, "returns": 1}}
assert detail["relay_filter_metadata_records_by_attach_phase"] == {
    "outer_attach_before_winsta": 1, "inside_winsta_attach": 0,
    "outer_attach_after_winsta": 0}
assert "system-module information and protected decisions" in detail["not_in_scope_categories"]
encoded = json.dumps(detail)
for value in ("99999999", "aaaaaaaa", "bbbbbbbb", "cccccccc", "dddddddd", "eeeeeeee",
              "12345678"):
    assert value not in encoded
assert "NtRaiseHardError" not in encoded
assert "private-filter-value" not in encoded

export_trace = trace.replace(
    "0024:trace:seh:",
    "0024:trace:relay:\x01Call kernelbase.FlsAlloc(11111111,22222222)\n"
    "0024:trace:seh:",
)
export_detail = module.summarize_trace(export_trace)
assert export_detail["observed_ordinary_exports_after_winsta_end"] == ["FlsAlloc"]
assert "11111111" not in json.dumps(export_detail)
assert "22222222" not in json.dumps(export_detail)

runtime_trace = export_trace.replace(
    "0024:trace:seh:",
    "0024:Call kernelbase.HeapAlloc(33333333,44444444)\n"
    "0024:Ret kernelbase.HeapAlloc() retval=ffffffffffffffff\n"
    "0024:Call kernelbase.LCMapStringEx(55555555,66666666)\n"
    "0024:Call kernelbase.WaitOnAddress(77777777,88888888)\n"
    "0024:trace:seh:",
)
runtime_detail = module.summarize_trace(runtime_trace, "runtime")
assert runtime_detail["observed_exports_by_category"]["heap-and-virtual-memory"] == [
    "HeapAlloc", "HeapFree"]
assert runtime_detail["observed_exports_by_category"]["locale-and-text"] == ["LCMapStringEx"]
assert runtime_detail["observed_exports_by_category"]["synchronization"] == ["WaitOnAddress"]
assert runtime_detail["ordinary_relay_events_by_attach_phase"]["outer_attach_after_winsta"][
    "HeapFree"] == {"calls": 1, "returns": 1}
assert runtime_detail["ordinary_relay_events_by_attach_phase"]["inside_winsta_attach"][
    "EnterCriticalSection"]["calls"] == 1
for value in ("33333333", "44444444", "55555555", "66666666", "77777777", "88888888",
              "ffffffffffffffff", "99999999", "aaaaaaaa", "bbbbbbbb"):
    assert value not in json.dumps(runtime_detail)

include = module.render_relay_include("runtime")
assert "kernelbase.HeapAlloc" in include
assert "kernel32.WaitOnAddress" in include
for forbidden in ("NtQuerySystemInformation", "NtRaiseHardError", "NtTerminateProcess",
                  "LoadLibraryW", "GetCommandLineW"):
    assert forbidden not in include

filesystem_include = module.render_relay_include("filesystem-metadata")
for allowed in ("kernelbase.CreateFileW", "kernel32.GetFileAttributesW",
                "kernelbase.FindNextFileW"):
    assert allowed in filesystem_include
for forbidden in ("ReadFile", "WriteFile", "RegQueryValueExW", "NtQuerySystemInformation"):
    assert forbidden not in filesystem_include

registry_trace = trace.replace(
    "0024:trace:seh:",
    "0024:Call advapi32.RegOpenKeyExW(80000001,secret-key-path,00000000,00020019,11111111)\n"
    "0024:Ret advapi32.RegOpenKeyExW() retval=00000000\n"
    "0024:Call advapi32.RegQueryInfoKeyW(11111111,22222222,33333333)\n"
    "0024:Ret advapi32.RegQueryInfoKeyW() retval=00000005\n"
    "0024:Call advapi32.RegCloseKey(11111111)\n"
    "0024:Ret advapi32.RegCloseKey() retval=00000000\n"
    "0024:trace:seh:",
)
registry_detail = module.summarize_trace(registry_trace, "registry-metadata")
assert registry_detail["observed_exports_by_category"]["registry-metadata"] == [
    "RegOpenKeyExW", "RegQueryInfoKeyW", "RegCloseKey"]
assert registry_detail["safe_results_by_attach_phase"]["outer_attach_after_winsta"] == {
    "RegOpenKeyExW": {"status-success": 1},
    "RegQueryInfoKeyW": {"status-0x00000005": 1},
    "RegCloseKey": {"status-success": 1},
}
assert "registry values and security/access-control APIs" in \
    registry_detail["not_in_scope_categories"]
registry_include = module.render_relay_include("registry-metadata")
for allowed in ("advapi32.RegOpenKeyExW", "advapi32.RegCreateKeyExW",
                "advapi32.RegQueryInfoKeyW", "advapi32.RegCloseKey"):
    assert allowed in registry_include
for forbidden in ("RegQueryValueExW", "RegGetKeySecurity", "RegSetValueExW",
                  "RegDeleteKeyW", "NtOpenKey", "GetFileAttributesW"):
    assert forbidden not in registry_include

fls_value2_trace = trace.replace(
    "0024:trace:seh:",
    "0024:Call kernelbase.FlsGetValue2(0000000011111111)\n"
    "0024:Ret kernelbase.FlsGetValue2() retval=0000000000000000\n"
    "0024:Call kernelbase.FlsGetValue2(0000000022222222)\n"
    "0024:Ret kernelbase.FlsGetValue2() retval=0000000033333333\n"
    "0024:trace:seh:",
)
fls_value2_detail = module.summarize_trace(fls_value2_trace, "fls-value2")
assert fls_value2_detail["observed_exports_by_category"]["fls-value2"] == [
    "FlsGetValue2"]
assert fls_value2_detail["safe_results_by_attach_phase"]["outer_attach_after_winsta"] == {
    "FlsGetValue2": {"null": 1, "non-null": 1}}
assert "11111111" not in json.dumps(fls_value2_detail)
assert "22222222" not in json.dumps(fls_value2_detail)
assert "33333333" not in json.dumps(fls_value2_detail)
assert module.render_relay_include("fls-value2") == "kernelbase.FlsGetValue2"

module_handle_trace = trace.replace(
    "0024:trace:seh:",
    "0024:Call KERNEL32.GetModuleHandleExW(0000000000000002,L\\\"secret.dll\\\",0000000011111111)\n"
    "0024:Ret KERNEL32.GetModuleHandleExW() retval=0000000000000001\n"
    "0024:trace:seh:",
)
module_handle_detail = module.summarize_trace(module_handle_trace, "getmodulehandleex")
assert module_handle_detail["observed_exports_by_category"]["module-handle"] == [
    "GetModuleHandleExW"]
assert module_handle_detail["safe_results_by_attach_phase"]["outer_attach_after_winsta"] == {
    "GetModuleHandleExW": {"true": 1}}
assert "11111111" not in json.dumps(module_handle_detail)
assert module.render_relay_include("getmodulehandleex").endswith(
    "kernel32.GetLastError;kernelbase.GetLastError")

loadlibrary_trace = trace.replace(
    "0024:trace:seh:",
    "0024:Call KERNEL32.LoadLibraryExW(L\\\"secret.dll\\\",0000000000000000,0000000000000800)\n"
    "0024:Ret KERNEL32.LoadLibraryExW() retval=0000000000000000\n"
    "0024:Call KERNEL32.GetLastError(next-selected-after=LoadLibraryExW)\n"
    "0024:Ret KERNEL32.GetLastError() result=last-error-0x0000007e\n"
    "0024:trace:seh:",
)
loadlibrary_detail = module.summarize_trace(loadlibrary_trace, "loadlibraryex")
assert loadlibrary_detail["observed_exports_by_category"]["module-loading"] == [
    "LoadLibraryExW", "GetLastError"]
assert loadlibrary_detail["safe_results_by_attach_phase"]["outer_attach_after_winsta"] == {
    "LoadLibraryExW": {"null": 1}, "GetLastError": {"last-error-0x0000007e": 1}}
assert "0000000000000800" not in json.dumps(loadlibrary_detail)
assert "secret.dll" not in json.dumps(loadlibrary_detail)
assert module.render_relay_include("loadlibraryex").endswith(
    "kernel32.GetLastError;kernelbase.GetLastError")

with tempfile.TemporaryDirectory() as directory:
    root = Path(directory)
    baseline = root / "baseline.json"
    relay = root / "relay.json"
    log = root / "relay.log"
    baseline.write_text('{"windows_exit_code":"0xc00000bb"}')
    relay.write_text('{"windows_exit_code":"0xc00000bb"}')
    log.write_text(trace)
    result = module.compare(baseline, [("filtered", relay, log)])
    assert result["traces"][0]["baseline_status_preserved"] is True

    output = subprocess.check_output([
        sys.executable, tool, "--baseline-summary", str(baseline),
        "--trace", "filtered", str(relay), str(log),
    ], text=True)
    assert json.loads(output) == result

    relay.write_text('{"windows_exit_code":"0x00000001"}')
    result = module.compare(baseline, [("perturbed", relay, log)])
    assert result["traces"][0]["baseline_status_preserved"] is False

print("Attach-gap comparison tests passed")
