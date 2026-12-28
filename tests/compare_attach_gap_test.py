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
0024:trace:relay:Ret kernelbase.VirtualProtect(aaaaaaaa,bbbbbbbb,cccccccc) retval=00000001
0024:trace:module:process_attach (L\"winsta.dll\",0000000000000000) - START
0024:trace:module:MODULE_InitDLL (0000000012345678 L\"winsta.dll\",PROCESS_ATTACH,0000000000000000) - CALL
0024:trace:module:MODULE_InitDLL (0000000011112222 L\"kernelbase.dll\",PROCESS_ATTACH,0000000000000000) - CALL
0024:trace:module:MODULE_InitDLL (0000000011112222,PROCESS_ATTACH,0000000000000000) - RETURN 1
0024:trace:module:MODULE_InitDLL (0000000012345678,PROCESS_ATTACH,0000000000000000) - RETURN 1
0024:trace:module:process_attach (L\"winsta.dll\",0000000000000000) - END
0030:trace:relay:Ret kernelbase.GetProcAddress(dddddddd,eeeeeeee) retval=ffffffff
0024:trace:seh:handle_syscall_opcode rax 0x1234, rip 0x5678
0024:fixme:ntdll:NtRaiseHardError sanitized fixture marker
"""

detail = module.summarize_trace(trace)
assert detail["target_thread"] == "0024"
assert detail["winsta_process_attach_end_seen"] is True
assert detail["winsta_entry_return_observed"] is True
assert detail["player_entry_return_observed"] is None
assert detail["player_process_attach_end_seen"] is False
assert detail["target_thread_records_after_winsta_end"] == 2
assert detail["selected_ordinary_exports_after_winsta_end"] == []
encoded = json.dumps(detail)
for value in ("aaaaaaaa", "bbbbbbbb", "cccccccc", "dddddddd", "eeeeeeee", "12345678"):
    assert value not in encoded
assert "NtRaiseHardError" not in encoded

export_trace = trace.replace(
    "0024:trace:seh:",
    "0024:trace:relay:Call kernelbase.FlsAlloc(11111111,22222222)\n"
    "0024:trace:seh:",
)
export_detail = module.summarize_trace(export_trace)
assert export_detail["selected_ordinary_exports_after_winsta_end"] == ["FlsAlloc"]
assert "11111111" not in json.dumps(export_detail)
assert "22222222" not in json.dumps(export_detail)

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
