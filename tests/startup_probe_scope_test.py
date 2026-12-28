"""Keep the default startup probe suite away from system-module queries."""
from pathlib import Path

root = Path(__file__).resolve().parents[1]
makefile = (root / "Makefile").read_text()
runner = (root / "tests/wine_startup_probes.py").read_text()

for target in ("startup-probes", "startup-probe-test"):
    line = next(line for line in makefile.splitlines()
                if line.startswith(f"{target}:"))
    assert "windows-systeminfo-probe.exe" not in line

assert "windows-systeminfo-probe.exe" not in runner
assert "NtQuerySystemInformation(" not in runner
print("Startup probe scope test passed")
