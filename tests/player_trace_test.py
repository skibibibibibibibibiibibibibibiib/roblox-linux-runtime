"""Verify Player diagnostics drop raw paths, pointers, and other arguments."""
import importlib.util
from pathlib import Path

project = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("player_trace", project / "tools/player_trace.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
compare_spec = importlib.util.spec_from_file_location(
    "compare_attach_gap", project / "tools/compare_attach_gap.py")
compare = importlib.util.module_from_spec(compare_spec)
compare_spec.loader.exec_module(compare)

raw = r'''\
0024:trace:module:process_attach (L"RobloxPlayerBeta.dll",0000000011111111) - START
0024:trace:module:MODULE_InitDLL (0000000011111111 L"RobloxPlayerBeta.dll",PROCESS_ATTACH,0000000022222222) - CALL
0024:trace:module:MODULE_InitDLL (0000000033333333 L"private-secret-driver.dll",PROCESS_ATTACH,0000000044444444) - CALL
0024:trace:module:MODULE_InitDLL (0000000033333333,PROCESS_ATTACH,0000000044444444) - RETURN 1
0024:trace:module:process_attach (L"winsta.dll",0000000055555555) - START
0024:trace:module:process_attach (L"winsta.dll",0000000055555555) - END
0024:Call kernelbase.CreateFileW(0000000000000001,L"Z:\\Users\\private-user\\private-file.dat",aaaaaaaa,bbbbbbbb)
0024:Ret kernelbase.CreateFileW() retval=0000000000001234
0024:Call kernelbase.GetFileAttributesW(0000000000000002,L"Z:\\private\\missing.dat")
0024:Ret kernelbase.GetFileAttributesW() retval=ffffffff
0024:Call kernelbase.FindNextFileW(0000000000000003,0000000000000004)
0024:Ret kernelbase.FindNextFileW() retval=00000001
0024:Call kernelbase.HeapFree(0000000000000005,0000000000000000,0000000000000006)
0024:Ret kernelbase.HeapFree() retval=00000001
0024:Call advapi32.RegOpenKeyExW(80000001,L"Software\\private-registry-path",00000000,00020019,0000000011111111)
0024:Ret advapi32.RegOpenKeyExW() retval=00000000
0024:Call advapi32.RegQueryInfoKeyW(0000000011111111,0000000022222222,0000000033333333,0000000044444444)
0024:Ret advapi32.RegQueryInfoKeyW() retval=0000000000000005
0024:Call advapi32.RegCloseKey(0000000011111111)
0024:Ret advapi32.RegCloseKey() retval=00000000
0024:Call kernelbase.ReadFile(0000000000000abc,secret-file-path,0000000000000def,0000000000000123,0000000000000456)
0024:Ret kernelbase.ReadFile() retval=0000000000000007
0024:trace:seh:handle_syscall_opcode rax 0x1234, rip 0x5678
0024:fixme:ntdll:NtRaiseHardError secret=credential-value
0024:trace:relay:load_list L"RelayInclude" = L"private-filter-value"
0030:Call kernelbase.CreateFileW(0000000000000007,L"Z:\\other-user\\other.dat")
windows_exit_code=0xc00000bb
'''

safe = module.sanitize_trace_log(raw, "0024", "filesystem-metadata")
assert "0001:trace:relay:Call kernelbase.CreateFileW(<arguments omitted>)" in safe
assert "0001:trace:relay:Ret kernelbase.CreateFileW() result=handle-present" in safe
assert "0001:trace:relay:Ret kernelbase.GetFileAttributesW() result=attributes-unavailable" in safe
assert "0001:trace:relay:Ret kernelbase.FindNextFileW() result=true" in safe
assert "0001:trace:relay:Ret kernelbase.HeapFree() result=true" in safe
assert "RegOpenKeyExW" not in safe
assert "ReadFile" not in safe
assert "0001:trace:seh:handle_syscall_opcode <details omitted>" in safe
assert "0001:record:stub-notice" in safe
assert "L\"RobloxPlayerBeta.dll\"" in safe
assert "L\"winsta.dll\"" in safe
assert "private-secret-driver.dll" not in safe
assert "private-user" not in safe
assert "private-file.dat" not in safe
assert "missing.dat" not in safe
assert "credential-value" not in safe
assert "private-filter-value" not in safe
assert "private-registry-path" not in safe
assert "secret-file-path" not in safe
assert "00020019" not in safe
assert "11111111" not in safe
assert "22222222" not in safe
assert "33333333" not in safe
assert "44444444" not in safe
assert "other-user" not in safe
assert "0000000011111111" not in safe
assert "000000001234" not in safe
assert "0000000000001234" not in safe
assert "0000000000000007" not in safe
assert "windows_exit_code=0xc00000bb" in safe
assert "record:omitted-summary phase=outer_attach_after_winsta relay=8 other=0" in safe
assert module.attach_start_pattern("registry-probe.dll").search(
    '0024:trace:module:process_attach (L"registry-probe.dll",0) - START')
assert module.c_runtime_module_names([
    r"C:\windows\system32\ucrtbase.dll",
    r"C:\windows\system32\vcruntime140_1.dll",
    r"C:\windows\system32\api-ms-win-crt-runtime-l1-1-0.dll",
    r"C:\windows\system32\private-driver.dll",
]) == [
    "api-ms-win-crt-runtime-l1-1-0.dll", "ucrtbase.dll", "vcruntime140_1.dll"
]
runtime_failures = r'''\
0024:err:module:import_dll Library ucrtbase.dll (needed by app) not found
0024:err:module:import_dll Library private-driver.dll (needed by app) not found
0030:err:module:import_dll Library vcruntime140.dll (needed by app) not found
'''
assert module.c_runtime_missing_modules(runtime_failures, "0024") == ["ucrtbase.dll"]
fls_value2_raw = r'''\
0024:Call kernelbase.FlsGetValue2(0000000011111111)
0024:Ret kernelbase.FlsGetValue2() retval=0000000000000000
0024:Call kernelbase.FlsGetValue2(0000000022222222)
0024:Ret kernelbase.FlsGetValue2() retval=0000000033333333
'''
fls_value2_safe = module.sanitize_trace_log(fls_value2_raw, "0024", "fls-value2")
assert "kernelbase.FlsGetValue2(<arguments omitted>)" in fls_value2_safe
assert "result=null" in fls_value2_safe
assert "result=non-null" in fls_value2_safe
for private in ("11111111", "22222222", "33333333"):
    assert private not in fls_value2_safe

module_handle_raw = r'''\
0024:Call KERNEL32.GetModuleHandleExW(0000000000000000,L"Z:\\private\\secret-module.dll",0000000011111111)
0024:Ret KERNEL32.GetModuleHandleExW() retval=0000000000000000
0024:Call KERNEL32.GetLastError()
0024:Ret KERNEL32.GetLastError() retval=000000000000007e
0024:Call KERNELBASE.GetModuleHandleExW(0000000000000006,0000000022222222,0000000033333333)
0024:Ret KERNELBASE.GetModuleHandleExW() retval=0000000000000001
0024:Call KERNELBASE.GetLastError()
0024:Ret KERNELBASE.GetLastError() retval=0000000000001234
'''
module_handle_safe = module.sanitize_trace_log(
    module_handle_raw, "0024", "getmodulehandleex")
assert "flags=0x00000000;module-argument=module-name;output-pointer=omitted" in module_handle_safe
assert "flags=0x00000006;module-argument=address;output-pointer=omitted" in module_handle_safe
assert "GetModuleHandleExW() result=false" in module_handle_safe
assert "GetModuleHandleExW() result=true" in module_handle_safe
assert "GetLastError() result=last-error-0x0000007e" in module_handle_safe
assert "0000000000001234" not in module_handle_safe
for private in ("secret-module.dll", "private", "11111111", "22222222", "33333333"):
    assert private not in module_handle_safe
assert compare.render_relay_include("getmodulehandleex") == (
    "kernel32.GetModuleHandleExW;kernelbase.GetModuleHandleExW;"
    "kernel32.GetLastError;kernelbase.GetLastError")

loadlibrary_raw = r'''\
0024:Call KERNEL32.LoadLibraryExW(L"Z:\\private\\secret-module.dll",0000000000000000,0000000000000800)
0024:Ret KERNEL32.LoadLibraryExW() retval=0000000000000000
0024:Call KERNEL32.GetLastError()
0024:Ret KERNEL32.GetLastError() retval=000000000000007e
'''
loadlibrary_safe = module.sanitize_trace_log(
    loadlibrary_raw, "0024", "loadlibraryex")
assert "flags=0x00000800;module-argument=module-name;file-handle=null" in loadlibrary_safe
assert "LoadLibraryExW() result=null" in loadlibrary_safe
assert "GetLastError(next-selected-after=LoadLibraryExW)" in loadlibrary_safe
assert "last-error-0x0000007e" in loadlibrary_safe
for private in ("secret-module.dll", "0000000000000000"):
    assert private not in loadlibrary_safe
assert compare.render_relay_include("loadlibraryex") == (
    "kernel32.LoadLibraryExW;kernelbase.LoadLibraryExW;"
    "kernel32.GetLastError;kernelbase.GetLastError")

detail = compare.summarize_trace(safe, "filesystem-metadata")
assert detail["observed_exports_by_category"]["filesystem-metadata"] == [
    "CreateFileW", "GetFileAttributesW", "FindNextFileW"]
assert detail["safe_results_by_attach_phase"]["outer_attach_after_winsta"] == {
    "CreateFileW": {"handle-present": 1},
    "GetFileAttributesW": {"attributes-unavailable": 1},
    "FindNextFileW": {"true": 1},
    "HeapFree": {"true": 1},
}
assert detail["other_target_thread_record_classes_after_winsta"] == {
    "seh_diagnostics": 1, "stub_notices": 1}
assert "file contents and read/write APIs" in detail["not_in_scope_categories"]
assert detail["sanitizer_omission_counts_by_attach_phase"]["outer_attach_after_winsta"] == {
    "relay_records": 8, "other_target_thread_records": 0}

registry_safe = module.sanitize_trace_log(raw, "0024", "registry-metadata")
assert "RegOpenKeyExW" in registry_safe
assert "ReadFile" not in registry_safe
assert "CreateFileW" not in registry_safe
assert "private-registry-path" not in registry_safe
assert "secret-file-path" not in registry_safe
registry_detail = compare.summarize_trace(registry_safe, "registry-metadata")
assert registry_detail["observed_exports_by_category"]["registry-metadata"] == [
    "RegOpenKeyExW", "RegQueryInfoKeyW", "RegCloseKey"]
assert registry_detail["safe_results_by_attach_phase"]["outer_attach_after_winsta"] == {
    "RegOpenKeyExW": {"status-success": 1},
    "RegQueryInfoKeyW": {"status-0x00000005": 1},
    "RegCloseKey": {"status-success": 1},
}
assert "registry values and security/access-control APIs" in \
    registry_detail["not_in_scope_categories"]
assert registry_detail["sanitizer_omission_counts_by_attach_phase"][
    "outer_attach_after_winsta"] == {
        "relay_records": 10, "other_target_thread_records": 0}

print("Player trace redaction tests passed")
