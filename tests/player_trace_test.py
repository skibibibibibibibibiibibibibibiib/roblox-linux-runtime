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
0024:trace:seh:handle_syscall_opcode rax 0x1234, rip 0x5678
0024:fixme:ntdll:NtRaiseHardError secret=credential-value
0024:trace:relay:load_list L"RelayInclude" = L"private-filter-value"
0030:Call kernelbase.CreateFileW(0000000000000007,L"Z:\\other-user\\other.dat")
windows_exit_code=0xc00000bb
'''

safe = module.sanitize_trace_log(raw, "0024")
assert "0001:trace:relay:Call kernelbase.CreateFileW(<arguments omitted>)" in safe
assert "0001:trace:relay:Ret kernelbase.CreateFileW() result=handle-present" in safe
assert "0001:trace:relay:Ret kernelbase.GetFileAttributesW() result=attributes-unavailable" in safe
assert "0001:trace:relay:Ret kernelbase.FindNextFileW() result=true" in safe
assert "0001:trace:relay:Ret kernelbase.HeapFree() result=true" in safe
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
assert "other-user" not in safe
assert "0000000011111111" not in safe
assert "000000001234" not in safe
assert "0000000000001234" not in safe
assert "0000000000000007" not in safe
assert "windows_exit_code=0xc00000bb" in safe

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

print("Player trace redaction tests passed")
