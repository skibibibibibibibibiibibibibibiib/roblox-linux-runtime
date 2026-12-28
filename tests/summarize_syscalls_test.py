"""Ensure Wine syscall summaries retain statuses but discard call arguments."""
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile

project = Path(__file__).resolve().parents[1]
tool = project / "tools/summarize_syscalls.py"
spec = importlib.util.spec_from_file_location("summarize_syscalls", tool)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

fixture = """\
0024:SysCall  NtQuerySystemInformation(0000004d,aaaaaaaaaaaaaaaa,00001000,bbbbbbbbbbbbbbbb)
0024:SysRet   NtQuerySystemInformation() retval=00000000
0024:SysCall  NtRaiseHardError(50000018,00000004,00000003,cccccccccccccccc,00000000,dddddddddddddddd)
0024:fixme:ntdll:NtRaiseHardError this line must not be copied to the report
0024:SysRet   NtRaiseHardError() retval=c0000002
0024:SysCall  NtTerminateProcess(ffffffffffffffff,c00000bb)
0030:SysCall  NtQuerySystemInformation(0000004d,eeeeeeeeeeeeeeee,00001000,ffffffffffffffff)
0030:SysRet   NtQuerySystemInformation() retval=00000000
"""

result = module.summarize(fixture)
assert result["target_thread"] == "0024"
assert result["thread_selection"] == "first NtQuerySystemInformation class 0x4d"
assert result["events"] == [
    {"line": 1, "api": "NtQuerySystemInformation", "system_information_class": "0x0000004d",
     "return_status": "0x00000000"},
    {"line": 3, "api": "NtRaiseHardError", "return_status": "0xc0000002"},
    {"line": 6, "api": "NtTerminateProcess", "requested_exit_status": "0xc00000bb"},
]
serialized = json.dumps(result)
for pointer in ("aaaaaaaa", "bbbbbbbb", "cccccccc", "dddddddd", "eeeeeeee", "this line"):
    assert pointer not in serialized

explicit = module.summarize(fixture, "0030")
assert explicit["target_thread"] == "0030"
assert len(explicit["events"]) == 1
try:
    module.summarize("0024:SysCall NtClose(00000001)\n")
except ValueError as error:
    assert "--thread" in str(error)
else:
    raise AssertionError("missing class 0x4d did not require explicit thread selection")

with tempfile.TemporaryDirectory() as directory:
    log = Path(directory) / "fixture.log"
    log.write_text(fixture)
    output = subprocess.check_output([sys.executable, tool, str(log)], text=True)
    assert json.loads(output) == result

print("Wine syscall summary tests passed")
