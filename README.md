# Roblox Linux Runtime

An ongoing experiment in running the official Windows Roblox Player on Linux
using Wine and a Linux-backed integration layer. The goal is native desktop
operation without Android emulation or a virtual machine.

**The Roblox Player does not start, because it refuses to run under Wine.**
Its last action before exiting with `0xC00000BB` (`STATUS_NOT_SUPPORTED`) is
to request a message box titled "Version Error" that says "Wine is not
supported." Wine's `NtRaiseHardError` stub used to drop that message; the
patch in [Wine integration patch notes](docs/wine-integration-patch.md) logs
it. The exit is a decision made by the Player's Hyperion module, not a Wine
defect, and this project does not work around it. See
[the result](STARTUP_COMPARISON.md#the-players-exit-message). The earlier
investigation below predates this and is kept as a record; where it calls the
reason unknown, this result supersedes it.

A run with
Wine, DXVK and the bridge, and a fresh Wine-only run, both exited with
`0xC00000BB` (`STATUS_NOT_SUPPORTED`). The Player files had identical
SHA-256 hashes. Process creation succeeds, but no D3D11 or DXGI load or Wine
`err:` record has been observed. A minimal ordinary x64 PE in the same Wine
prefix reached its entry point and returned a known status.

Wine 11.23's syscall-channel trace pairs a successful nested `winsta.dll`
attach callback with return value `1`. The outer `RobloxPlayerBeta.dll`
attach still has no logged return before the Player calls process
termination with `STATUS_NOT_SUPPORTED`. Filtered relay and syscall
diagnostics preserved the baseline exit status. Expanded filtered relay
traces show one `HeapFree` call and return after the WinSta wrapper, with a
`TRUE` result; its caller is unknown. No other allowlisted calls appear in
that interval. A filesystem metadata/open profile also preserved the exit
and saw no selected file API in the attach interval. The trace still omits
environment, process-identity and network categories, along with file
reads/writes and registry value/security APIs. Two fresh-prefix registry
metadata runs each saw two `RegOpenKeyExW` calls before WinSta (one success,
one `0x00000002`), one successful `RegCloseKey`, and no allowlisted registry
call after WinSta. An ordinary Windows PE reproduced the documented missing
key status and successfully exercised open, create, metadata-query and close
calls without reading values. The Player's registry paths are intentionally
not captured, so the status cannot be tied to a specific key. These results do
not rule out other unobserved user-mode activity. The reason for termination
remains unknown.

A controlled comparison built vanilla upstream Wine 11.22 and 11.23 from
their exact source commits with identical x86-64 build settings. The same
Player SHA-256 (`9f0cc3e6c190656395700eedf7d548692d3c2b4d7dacc37d15640c138c6f30d6`)
was run three times on each release, from separate copy-on-write clones of
the same Wine-only prefix. All six launches created a process and returned
`0xC00000BB`; the ordinary x64 PE control returned its expected
`0x000051A7` sentinel on both releases. This does not support a regression
specific to Wine 11.23. It did not identify a cause or advance the Player to
its interface; no login or gameplay has been verified. See the
[controlled comparison](STARTUP_COMPARISON.md#controlled-wine-1122-versus-1123-result)
for source revisions and controls.

A focused review of the Wine 11.22 to 11.23 loader/runtime source changes
found no credible cause tied to the sanitized Player evidence. A small
ordinary x64 PE exercised the only plausible API-family candidate,
memory decommit/recommit protection behavior, and returned its expected
success status under both Wine builds. The Player trace shows `VirtualProtect`
but no evidence of that decommit/recommit sequence. No Wine fix was made and
the Player was not rerun. That version-difference lead is closed; see the
[source review and PE result](STARTUP_COMPARISON.md#focused-wine-1122-to-1123-source-review).

Two existing official installer logs also provide a coarse startup result:
both report `InstallerFailedToLaunchClient` after waiting about 99 seconds
for a startup signal. They name no failed Windows API or signal mechanism.
An ordinary x64 parent/child PE confirms that a standard named-event startup
handshake works under Wine 11.23, but the installer protocol is unknown and
no connection to the Player's failure is established. No Player-generated
runtime log or crash dump was present. The Player remains at
`0xC00000BB`; no interface or graphics initialization was reached. Later
targeted checks of two directly imported loader APIs found no failure: the
`GetModuleHandleExW` profile recorded no calls, and three observed
`LoadLibraryExW` calls returned non-null. No next API is selected because the
available evidence does not point to one; another trace needs a concrete
ordinary failure cue and must avoid security-sensitive behavior.

Bounded execution sampling was evaluated and rejected for this investigation.
This CachyOS workspace exposes the perf-event policy setting
`perf_event_paranoid=2`, but has no `perf`, `bpftrace`, `trace-cmd` or
`uftrace` executable. The Arch `perf`
package is available, but a general sample would expose instruction addresses
or stacks, while aggregate counters cannot identify API boundaries. No
sampled Player launch was performed.

An independent ordinary PE reproduces the missing `kernelbase.dll`
`FlsGetValue2` lookup; normal FLS operations and a separate DLL attach pass
after that lookup. Another ordinary PE reproduces Wine 11.23's
`NtRaiseHardError` result of `STATUS_NOT_IMPLEMENTED`. Neither observation is
linked to the Player's exit by current evidence, and no compatibility fix is
justified. No graphics initialization, login or gameplay has been verified.

A focused follow-up checked whether the target thread could resolve the
ordinary C runtime DLLs it loaded. One sanitized Wine 11.23 run on a
copy-on-write Wine-only prefix preserved `0xC00000BB`; it showed
`msvcrt.dll` and `ucrtbase.dll` loaded and no missing DLL from the narrow CRT
allowlist. A separate x64 PE importing UCRT `malloc`, `memcpy`, `strlen` and
`free` ran under the same Wine build and returned its expected sentinel.
This rules out a simple failure to load those CRT modules or resolve those
four imports. It does not test the full CRT startup path and does not explain
the Player's termination. A second ordinary x64 PE used Wine 11.23's UCRT
`mainCRTStartup` object, ran a `.CRT$XCU` initializer, validated `argc` and
`argv`, and returned its expected `0x41` status in a fresh temporary prefix.
That validates this Wine UCRT startup path, not Roblox's own startup. A
static import-table check found no direct UCRT, MSVCRT, VCRuntime or CRT API
set imports in either `RobloxPlayerBeta.exe` or `RobloxPlayerBeta.dll`; this
does not rule out transitive imports or dynamic loads. The matching
`RobloxPlayerBeta.dll` does directly import ordinary FLS, heap, loader and
memory APIs from `KERNEL32.dll`; import presence does not prove a call during
attach. The `GetModuleHandleExW` PE control passed, and the narrow Player
trace recorded no calls to it; this does not prove the API was never called
outside the observed Relay path. A separate narrow trace captured three
`LoadLibraryExW` calls before WinSta, each using flags `0x800`
(`LOAD_LIBRARY_SEARCH_SYSTEM32`), a non-null opaque module argument, a null
file handle, and a non-null result. The Player exit stayed `0xC00000BB`.
Names and pointers were omitted, so these successful loads do not identify
which dependencies were involved. The full
`make startup-probe-test` target passed under the packaged Wine 11.23 build.

A local Wine 11.23 patch now exports `FlsGetValue2` from `kernelbase.dll` and
forwards it from `kernel32.dll`. The independent FLS PE fails on unmodified
Wine because the export is absent, then passes on the patched build while
checking empty and populated FLS slots and `LastError` preservation. The
patched Player trace no longer records the prior missing-export warning, but
the process still exits with `0xC00000BB`. A narrowly filtered trace has
since confirmed one call during the outer DLL attach before the successful
WinSta attach callback; it returned null and the Player still exited with
`0xC00000BB`. A separate ordinary x64 PE now calls the patched export from
`DLL_PROCESS_ATTACH`, checks empty and populated FLS slots and `LastError`,
and passes under a fresh temporary prefix. This closes the missing-export
lead as a verified API gap with no established connection to the Player's
exit. No graphics or interface appeared. The patch and its licensing basis
are recorded in [Wine integration patch notes](docs/wine-integration-patch.md).

The [`Wine syscall summarizer`](tools/summarize_syscalls.py) extracts selected
syscall names and results without reporting pointer arguments. The
[`attach-gap reducer`](tools/compare_attach_gap.py) pairs same-thread loader
attach call/return markers and parses both Wine relay call formats. It
compares saved diagnostic exit statuses and emits API names and call counts
without arguments or pointer values. The Player trace collector now pipes
Wine output and writes only sanitized target-thread markers and safe result
classes. A second allowlist in the collector drops Relay records outside the
selected profile before writing the trace. Its synthetic regression tests
run as part of `make test`.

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
[upstream project review](docs/upstream-project-review.md). The strategic
compatibility assessment is in
[compatibility strategy](docs/compatibility-strategy.md).

## Compatibility strategy

Roblox's published PC requirements list 64-bit Windows 10/11 and state that
Linux is unsupported. This defines the supported-platform boundary; it does
not establish why this Player exits under Wine or prove that Wine cannot run
it. Our current evidence is an unresolved pre-graphics startup failure, not
a confirmed Wine API defect. The Wine-based route remains technically
coherent but conditional on a supported path or new, specific compatibility
evidence. The [compatibility strategy review](docs/compatibility-strategy.md)
records the architecture assessment, known facts, open hypotheses, and the
evidence gate.

## Verified scope

| Area | Result |
| --- | --- |
| Native runtime and Win64 synchronization | Native tests pass |
| Windows x64 bridge clients | Wine 11.23 integration tests pass, including concurrent clients and crash cleanup |
| D3D11 test application | Wine 11.23 and DXVK 3.2.1 rendered on an RTX 5070 under KDE Wayland |
| Hardware test | A 120-second synthetic run passed fullscreen, resizing, focus, input messages, multiple windows and bridge checks |
| Official Player | Installer downloaded the Player, but startup failed with the status above |
| UCRT import and startup | UCRT import PE and Wine `mainCRTStartup`/`.CRT$XCU` PE passed; Player exit unchanged |
| FLS `FlsGetValue2` | One null-returning Player call observed before WinSta attach; direct and `DLL_PROCESS_ATTACH` PE checks pass on the patch; Player retains `0xC00000BB` |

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

To run the standard UCRT startup PE, point the target at the Wine startup
object and import archive from the same Wine source/build:

```sh
make ucrt-crt-startup-test \
  WINE=/path/to/wine \
  WINE_CRT_MAIN_OBJ=/path/to/wine-source/dlls/ucrtbase/x86_64-windows/crt_main.o \
  WINE_UCRT_IMPORT_LIB=/path/to/wine/lib/wine/x86_64-windows/libucrtbase.a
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

The trace tool clears bridge and DXVK environment variables. It identifies
the target from the attach marker and does not enable the DLL inventory
channel by default. Wine output is piped and sanitized before any log file is
written; saved records omit arguments, pointers and unneeded module names.
The active investigation is tracked in
[issue #1](https://github.com/skibibibibibibibibiibibibibibiib/roblox-linux-runtime/issues/1).

Run the ordinary PE startup, FLS, hard-error, process-status and registry
metadata checks with `make startup-probe-test` in an environment with Wine,
Wine development headers/import libraries, Clang and LLD. The registry probes
read no values and test both normal entry-point calls and a DLL attach. The
hard-error probe is intended for Wine diagnostics; do not run it on a Windows
desktop. The default probe suite does not issue the system-module information
query.

## Development

Read [CONTRIBUTING.md](CONTRIBUTING.md) and the [roadmap](ROADMAP.md).
Development is ongoing. The WinSta callback's successful return is now
distinguished from its outer loader marker, and the Player DLL's attach still
has no return. Expanded status-preserving relay filters show one post-WinSta
`HeapFree` pair, but do not identify its caller. A file metadata/open filter
found no selected filesystem API calls before, inside or after the WinSta
wrapper. Two fresh-copy registry metadata traces found only ordinary key
opens and a close before WinSta; the `0x2` result was reproduced by an
ordinary PE and matches the documented missing-key outcome. Registry paths
and values were not recorded. No independently reproduced ordinary API
incompatibility is tied to the Player's exit. More API allowlists,
instruction sampling, Wine-version sweeps and further review of the
11.22-to-11.23 diff are not justified by current evidence. The focused source
review's memory-management candidate passed the same ordinary PE contract
test on both releases; the observed Player sequence does not establish
decommit/recommit. Existing installer output says the client did not signal
startup, but does not name an API or protocol. A generic ordinary
parent/child named-event handshake passes under Wine 11.23 and is not known to
be the installer's protocol. The later loader checks narrowed two ordinary
APIs without finding a failure: `GetModuleHandleExW` was not captured in the
selected attach interval, and three `LoadLibraryExW` calls succeeded. Loader
names and pointer values were withheld. Do not add more API allowlists,
Wine-version sweeps or speculative shims without a new evidence-backed
candidate. Security-related activity and system-module data remain out of
scope.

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
