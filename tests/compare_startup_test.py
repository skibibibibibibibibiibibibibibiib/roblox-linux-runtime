"""Check that comparison output contains only selected fields."""
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile

project = Path(__file__).resolve().parents[1]
tool = project / "tools/compare_startup.py"
spec = importlib.util.spec_from_file_location("player_trace", project / "tools/player_trace.py")
trace_module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(trace_module)
sample = 'Loaded L"Z:\\\\home\\\\private-user\\\\RobloxPlayerBeta.exe"'
redacted = trace_module.redact(sample, ())
assert "private-user" not in redacted and "RobloxPlayerBeta.exe" not in redacted
assert "Z:[local-path]" in redacted
with tempfile.TemporaryDirectory() as directory:
    root = Path(directory)
    summary = root / "summary.json"
    summary.write_text(json.dumps({
        "windows_exit_code": "0xC00000BB", "prefix": "private-path",
        "stages": [{"stage": "player-status", "exit_code": 0, "timed_out": False,
                    "extra": "private-data"}, {"stage": "private-stage"}]}))
    player = root / "player"
    player.write_bytes(b"fixture")
    log = root / "bridge.log"
    log.write_text("ready port=1234\nprivate-data\n")
    output = subprocess.check_output([
        sys.executable, tool, "--baseline-summary", summary, "--bridge-summary", summary,
        "--baseline-player", player, "--bridge-player", player, "--bridge-log", log,
        "--dxvk-log-dir", root], text=True)
    result = json.loads(output)
    assert result["same_windows_exit_code"] is True
    assert result["identical_player_files"] is True
    assert result["bridge_session_opens"] == result["bridge_dispatches"] == 0
    assert result["dxvk_log_files"] == 1
    assert "private" not in output and directory not in output
    summary.write_text('{"windows_exit_code":"private-data","stages":[]}')
    output = subprocess.check_output([
        sys.executable, tool, "--baseline-summary", summary, "--bridge-summary", summary], text=True)
    assert json.loads(output)["same_windows_exit_code"] is None
print("Startup comparison tests passed")
