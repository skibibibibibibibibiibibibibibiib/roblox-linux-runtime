# Roblox Linux Runtime

An ongoing experiment in running the official Windows Roblox Player on Linux
using Wine and a Linux-backed integration layer. The goal is native desktop
operation without Android emulation or a virtual machine.

**The Roblox Player does not currently start successfully.** A run with
Wine, DXVK and the bridge, and a fresh Wine-only run, both exited with
`0xC00000BB` (`STATUS_NOT_SUPPORTED`). The Player files had identical
SHA-256 hashes. Process creation succeeded. A targeted Wine trace shows the
Player image and core runtime modules loading, then the process exits. No
D3D11 or DXGI load or Wine `err:` record was observed. A minimal ordinary x64
PE in the same Wine prefix reached its entry point and returned a known
status. A separate probe reproduces a missing `kernelbase.dll` export lookup
for `FlsGetValue2`, which also appears in the Player trace. The Windows SDK
declares this export for Windows 10 targets, but its runtime availability and
the Player's dependency remain unknown. Standard FLS allocation, set, get
and free operations pass in that probe. The probe also records the export's
last-error behavior when available. This is a concrete compatibility
difference, but no evidence links it to the Player exit. The lookup appears
inside `RobloxPlayerBeta.dll`'s process-attach routine. A separate ordinary
DLL probe completes process attach after the same missing lookup, showing
that the lookup alone is not unconditionally fatal to Wine's loader. A
filtered relay trace preserved the baseline status and showed successful
memory protection, FLS allocation, `LCMapStringEx` resolution and
`winsta.dll` attach. A later syscall trace captured the Player querying
`SystemModuleInformationEx` successfully, receiving `STATUS_NOT_IMPLEMENTED`
from Wine's `NtRaiseHardError` stub, then explicitly calling
`NtTerminateProcess` with `STATUS_NOT_SUPPORTED`. Wine 11.23 returns
synthetic module information for that query. The query data and the Player's
reason for terminating were not inspected, so causality remains unknown. No
graphics initialization, login or gameplay has been verified.

The new [`Wine syscall summarizer`](tools/summarize_syscalls.py) extracts the
target thread's selected syscall names and results without reporting pointer
arguments or the system-module query buffer. It reproduces the observed
query, hard-error return and explicit process-exit request from the saved
trace; it does not identify why the Player selected that exit status.

## Architecture

- Wine supplies PE loading, DLL resolution, Windows APIs, process management,
  windowing and input. DXVK supplies D3D11/DXGI translation to Vulkan.
- The native C++ libraries implement timing, Unicode conversion and a subset
  of Win64 synchronization using the Microsoft x64 calling convention.
- The opt-in v2 bridge connects Windows test clients to Linux handlers over
  loopback connections. It supports concurrent requests, session cleanup and
  dispatch for events and system time. The older bridge remains available
  for regression tests.
- A Windows D3D11 test exercises presentation, input and the bridge. The
  launcher and desktop entry provide a starting point for KDE integration.
  The bridge does not automatically intercept Windows APIs or inject into
  the Player.

See [architecture decisions](docs/architecture.md), the
[compatibility matrix](COMPATIBILITY.md), [graphics tests](GUI.md) and the
[Player startup comparison](STARTUP_COMPARISON.md). The source and license
review of TuxBlox, Quadra and Rosemary is in
[upstream project review](docs/upstream-project-review.md).

## Verified scope

| Area | Result |
| --- | --- |
| Native runtime and Win64 synchronization | Native tests pass |
| Windows x64 bridge clients | Wine 11.23 integration tests pass, including concurrent clients and crash cleanup |
| D3D11 test application | Wine 11.23 and DXVK 3.2.1 rendered on an RTX 5070 under KDE Wayland |
| Hardware test | A 120-second synthetic run passed fullscreen, resizing, focus, input messages, multiple windows and bridge checks |
| Official Player | Installer downloaded the Player, but startup failed with the status above |

The hardware run used CachyOS/Arch and an NVIDIA driver reporting 620.85.02.
Input counts may include synthetic events. The graphics test is a simple
rendering workload and does not measure Roblox performance. Other hardware
and driver versions have not been verified by this project.

## Build and test

For the native build, use a C++17 compiler, Make and Python 3 for tests.

```sh
make
make test
```

For Windows x64 test binaries, also install Clang and lld-link. Wine is
required to run the Windows integration tests. The startup comparison helper
also needs Wine development headers and import libraries.

```sh
make windows-tests bridge-v2
make integration-test
make integration-v2
make startup-probe-test
python3 tools/summarize_syscalls.py /path/to/sanitized-wine-loader-seh.log
```

Set `WINE` to a Wine executable path if it is not on PATH. The integration
tests use temporary Wine prefixes. The v2 test checks Linux dispatch and
session cleanup as well as Windows test results. With Wine development
headers and libraries available, `make process-status-test` verifies that
the status helper can retrieve a Windows child's exit code. Its child is a
synthetic test executable and does not reproduce the Player failure.

The GUI build also needs Wine development headers and import libraries.
See [GUI.md](GUI.md) for paths, DXVK setup, isolated Xvfb tests and the
interactive Wayland hardware test.

```sh
make gui
DXVK_X64=/path/to/dxvk/x64 make gui-test
```

## Desktop launcher

With Wine installed, the launcher can start an official installer or an
existing Player executable. Startup success is currently unverified beyond
the failure described above.

```sh
./build/roblox-linux-launcher --installer "$HOME/Downloads/RobloxPlayerInstaller.exe"
./build/roblox-linux-launcher --player /path/to/RobloxPlayerBeta.exe
make install
```

`make install` installs the launcher, libraries, headers and desktop entry
under `~/.local` by default. Set `PREFIX` to change the destination.
The desktop may require selecting the entry as the Roblox URI handler.
The launcher accepts `--wine` and `--uri`. Persistent settings can be put
in `~/.config/roblox-linux-runtime/launcher.conf` with `player` and `wine`
entries.

## Startup diagnosis

The comparison and current evidence are in
[STARTUP_COMPARISON.md](STARTUP_COMPARISON.md). To repeat a non-invasive
Wine loader and exception trace with an initialized Wine prefix, an existing
unmodified Player file and the process status helper:

```sh
make process-status
python3 tools/player_trace.py \
  --wine /path/to/wine \
  --prefix /path/to/clean-prefix \
  --player /path/to/RobloxPlayerBeta.exe \
  --helper build/process-status.exe \
  --output /tmp/roblox-player-trace
```

Build the independent PE probes and process status helper with
`make startup-probes`, then compare them with the Player using an initialized
prefix that has no DXVK or bridge configured:

```sh
python3 tools/compare_player_probe.py \
  --wine /path/to/wine \
  --prefix /path/to/clean-prefix \
  --player /path/to/RobloxPlayerBeta.exe \
  --output /tmp/roblox-startup-comparison
```

The trace tool clears bridge and DXVK environment variables. The output
summary omits file paths and local Wine logs are redacted. Review diagnostics
before sharing. The active investigation is tracked in
[issue #1](https://github.com/skibibibibibibibibiibibibibibiib/roblox-linux-runtime/issues/1).

Run the ordinary PE startup, FLS, system-information, hard-error and process
status checks with `make startup-probe-test` in an environment with Wine,
Wine development headers/import libraries, Clang and LLD. The hard-error
probe is intended for Wine diagnostics; do not run it on a Windows desktop.
The system-information probe reports only status and returned length, not
module data.

## Development

Read [CONTRIBUTING.md](CONTRIBUTING.md) and the [roadmap](ROADMAP.md).
Development is ongoing. The Player's attach path now ends with an observed
explicit `NtTerminateProcess(..., STATUS_NOT_SUPPORTED)` call. The preceding
`SystemModuleInformationEx` query succeeds, and Wine 11.23 supplies synthetic
module data for it. That data may be relevant, but it is security-sensitive
and no attempt will be made to alter it to affect the Player's decision. The
next step is to look for an independently reproducible, non-security API
failure in the remaining pre-termination calls. No compatibility fix has
been justified yet.

## AI development transparency

This project is developed primarily using ChatGPT and OpenAI Codex.
Development has used ChatGPT Free with the Extra High thinking setting
alongside Codex. AI assists with much of the architecture, implementation,
debugging, testing and documentation. The project owner defines goals,
provides the development environment, runs tests, evaluates results and
directs the work. Contributions should include evidence of tests and
clearly describe limitations.

## Licensing and dependencies

Wine and DXVK are external dependencies and are not bundled. Consult the
licenses of [Wine](https://github.com/wine-mirror/wine/blob/master/COPYING.LIB)
and [DXVK](https://github.com/doitsujin/dxvk/blob/master/LICENSE) when
redistributing them. The project has not yet selected a license for its own
source. Public visibility alone does not grant a general reuse license.
