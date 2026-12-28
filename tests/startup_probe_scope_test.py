"""Keep the default startup probe suite away from system-module queries."""
from pathlib import Path

root = Path(__file__).resolve().parents[1]
makefile = (root / "Makefile").read_text()
runner = (root / "tests/wine_startup_probes.py").read_text()
registry_probe = (root / "tests/windows_registry_metadata_probe.c").read_text()
registry_attach_probe = (root / "tests/windows_registry_metadata_attach_dll.c").read_text()

for target in ("startup-probes", "startup-probe-test"):
    line = next(line for line in makefile.splitlines()
                if line.startswith(f"{target}:"))
    assert "windows-systeminfo-probe.exe" not in line

assert "windows-systeminfo-probe.exe" not in runner
assert "NtQuerySystemInformation(" not in runner
for allowed in ("RegOpenKeyW", "RegOpenKeyExW", "RegCreateKeyW",
                "RegCreateKeyExW", "RegQueryInfoKeyW", "RegCloseKey"):
    assert allowed in registry_probe
for forbidden in ("RegQueryValueEx", "RegSetValue", "RegGetKeySecurity",
                  "RegSetKeySecurity", "RegDeleteKey"):
    assert forbidden not in registry_probe
    assert forbidden not in registry_attach_probe
print("Startup probe scope test passed")
