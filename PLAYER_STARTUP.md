# Player startup record

## Observed result

**Resolved:** the Player exits because it refuses to run under Wine. It
requests a message box reading "Wine is not supported." immediately before
terminating. See
[STARTUP_COMPARISON.md](STARTUP_COMPARISON.md#the-players-exit-message). The
record below predates that result.

Wine 11.23 returns **0xC00000BB (STATUS_NOT_SUPPORTED)** for the unchanged
official x64 Player in a Wine + DXVK + bridge setup and in a fresh Wine-only
prefix. The tested Player executables had identical SHA-256 hashes. Wine
creates the process and the status helper retrieves the full exit code.

## Controlled Wine version comparison

The immediately preceding upstream release, Wine 11.22, was built and tested
alongside Wine 11.23 from exact upstream source commits
`9f8c4ae4d35c7ff4153267aba9618c026f5f5583` and
`6a4bd25bb98dd0a840bef4a5ee8e8f4e07f3a987`. Both were configured for x86-64
with the same host toolchain and flags. Three independent copy-on-write
clones per release started from the same Wine-only installed-player prefix.
Each clone contained the same unchanged Player SHA-256:
`9f0cc3e6c190656395700eedf7d548692d3c2b4d7dacc37d15640c138c6f30d6`.
Bridge and DXVK were disabled in both configurations, and no Wine debug
channels were enabled.

All six Player launches created a process and returned
`0xC00000BB` (three under each release). The ordinary x64 startup PE reached
its `0x000051A7` entry-point sentinel under both. The result does not support
a Wine 11.23-specific regression. No new compatibility defect was identified,
and the Player did not progress toward an observed interface, graphics
initialization, login or gameplay. The full controls and run table are in
[STARTUP_COMPARISON.md](STARTUP_COMPARISON.md).

## Wine 11.22 to 11.23 source review

The focused review found one plausible API-family candidate in Wine's
page-protection bookkeeping: upstream commit
[`17e0faedd9b42bee30b256f9967e820fbe1e3f3c`](https://gitlab.winehq.org/wine/wine/-/commit/17e0faedd9b42bee30b256f9967e820fbe1e3f3c)
and related commits changed decommit/recommit protection bookkeeping. An
ordinary x64 PE exercised reserve, commit, `VirtualProtect`, decommit,
recommit and `VirtualQuery`; it returned `0x000052A1` under both Wine 11.22
and 11.23. It checks the documented requested protection after recommit and
does not inspect the undefined `Protect` field while the page is reserved.
The sanitized Player evidence contains successful `VirtualProtect` calls but
does not establish decommit or recommit. The test therefore found neither a
version-specific difference nor a supported connection to Roblox. Other
reviewed loader/syscall changes also had no matching observed behavior. No
Wine fix was justified, and Roblox was not rerun. The version-difference
source review is closed; details and exact commits are in
[STARTUP_COMPARISON.md](STARTUP_COMPARISON.md#focused-wine-1122-to-1123-source-review).

## C runtime module and import check

The custom Wine 11.23 build and an existing initialized Wine-only prefix were
available in the project workspace even though Wine was not on `PATH`. A
fresh prefix could not be initialized by that x86-64-only build, so the
focused test used a copy-on-write clone of the existing Wine-only prefix.
Bridge and DXVK were absent.

One unchanged Player launch used the existing sanitized loader/exception
collector with `+module,+loaddll` and an expected exit of
`0xC00000BB`. The Windows exit matched. The target thread loaded
`msvcrt.dll` and `ucrtbase.dll`; no missing DLL name from the CRT-only
allowlist was observed. D3D11 and DXGI were not loaded and the Player did not
open an interface. Since this was one run, it establishes only this bounded
observation, not a general claim that all runtime dependencies resolve.

An independent x64 PE importing UCRT `malloc`, `memcpy`, `strlen`, and `free`
ran on that Wine 11.23 build in the same kind of copy-on-write prefix and
returned its expected `0x5C21` Windows exit sentinel (the low byte is visible
through the Unix process status). The prefix's `ucrtbase.dll` matched the
DLL in the Wine install. This verifies those four imports and calls. The PE
uses a custom entry point, so normal C runtime startup, exception handling,
thread-local initialization, and C++ constructors are not covered.
The complete `make startup-probe-test` target also passed under the packaged
Wine 11.23 build, including the new PE and the existing independent probes.

The test excludes a simple missing `msvcrt.dll`/`ucrtbase.dll` load or a
failure resolving those four UCRT exports as an explanation. A further
ordinary x64 PE links Wine 11.23's `mainCRTStartup` object and UCRT import
archive, includes a `.CRT$XCU` initializer, validates `argc`/`argv` in `main`,
and returns sentinel `0x41`. It passed under a fresh temporary prefix. This
checks Wine's normal UCRT process-startup path; it does not prove that Roblox
uses this path. A static import-table check found no direct UCRT, MSVCRT,
VCRuntime or CRT API-set imports in the Player EXE or `RobloxPlayerBeta.dll`.
The `RobloxPlayerBeta.dll` bytes in the trace prefix match the earlier
installed copy; that DLL directly imports ordinary FLS, heap, loader and
memory APIs from `KERNEL32.dll`. Import presence alone does not establish a
call during attach. The `GetModuleHandleExW` PE control passed all selected
documented cases: named lookup with reference increment, unchanged refcount,
null-name process handle, from-address lookup, and missing-module failure
with `GetLastError()==0x7e`. Its Player Relay profile recorded no
`GetModuleHandleExW` calls in the observed attach interval. The test control
shows that the profile can capture and redact the API, but missing Relay
records alone do not prove that no other path called it.

A separate fresh-prefix profile selected only `LoadLibraryExW` and the
natural `GetLastError` follow-up. It recorded three calls before WinSta,
each with flags `0x00000800`, an opaque non-null module argument, a null file
handle, and a non-null return. No failed `LoadLibraryExW` call was observed,
so there was no associated error status. Two unrelated `GetLastError` Relay
records were omitted rather than attributed. The Player still exited with
`0xC00000BB`; D3D11 and DXGI were not loaded. This confirms some system32
search loads succeeded before WinSta but does not identify their names or
establish that module loading caused the later termination. No Wine fix was
justified. API flags and return classes are recorded in sanitized output;
module names and pointer values are never written.

No Wine shim was added. The PE and runner are available through `make
ucrt-crt-startup-test` when the Wine CRT startup object and import archive
paths are provided.

## `FlsGetValue2` compatibility check

The earlier sanitized attach trace showed a `FlsGetValue2` lookup in
`kernelbase.dll` failing during Player attach. Wine 11.23's `FlsGetValue`
implementation calls `RtlFlsGetValue` and clears `LastError` on success. A
public C++ standards proposal describes `FlsGetValue2` on Windows 11 24H2+
as the FLS read that leaves `LastError` unchanged; Microsoft documents the
underlying per-fiber slot behavior for `FlsGetValue` ([proposal](https://www.open-std.org/jtc1/sc22/wg21/docs/papers/2026/p4506r0.pdf#page=9),
[Microsoft FLS documentation](https://learn.microsoft.com/en-us/windows/desktop/api/fibersapi/nf-fibersapi-flsgetvalue)).
The available sources are not a Microsoft API reference page for the new
export, so this contract attribution remains bounded by those public
references.

The local Wine patch adds the `kernelbase` implementation and export, the
`kernel32` forwarder, and the header declaration. It reads through Wine's
existing `RtlFlsGetValue` without the `FlsGetValue` wrapper that resets
`LastError`; invalid FLS indices return null. The patch is against upstream
Wine 11.23 commit `6a4bd25bb98dd0a840bef4a5ee8e8f4e07f3a987`. No ReactOS,
TuxBlox, Quadra or other third-party code was copied. Wine's original source
license headers remain in place; Wine is LGPL 2.1-or-later.

An independent x64 PE dynamically resolves `FlsGetValue2` from both
`kernelbase.dll` and `kernel32.dll`. It checks an empty slot, a populated
slot, and that each read preserves a sentinel `LastError`. On unmodified
Wine 11.23 it fails at the missing export with low-byte status `0x21`. After
rebuilding Wine's `kernelbase.dll` and `kernel32.dll`, it passes with sentinel
`0x41`. The regression is available as `make fls-value2-test` with `WINE`
pointing to the patched build and `WINEPREFIX` to an initialized prefix.

The unchanged Player was then run under the same patched Wine 11.23 build
and Wine-only copy-on-write prefix with a Relay allowlist for only
`kernelbase.FlsGetValue2`. The trace recorded one call and one return with a
null result during outer attach before the WinSta callback. It recorded no
such call inside or after the WinSta callback. The Windows process still
exited `0xC00000BB`, matching the light baseline. This confirms the API is
called and returns null once in that trace; it does not establish why the
caller uses the result or connect it to termination. No graphics or interface
appeared. No API arguments, pointers or protected information were collected.

The standalone FLS test now includes a small DLL that exercises the same API
from its own `DLL_PROCESS_ATTACH` callback. Its checks of an empty slot, a
populated slot and preserved `LastError` pass under a fresh temporary prefix.
The ordinary control therefore reproduces the observed attach context and
confirms the patched implementation's behavior for those cases. The
`FlsGetValue2` lead is closed as an API compatibility gap without a demonstrated
causal relation to Roblox's exit.

## Existing installer diagnostic

The existing Wine-only prefix already contained two official installer logs
from unchanged installation/launch attempts under Wine 11.23. Both report
`InstallerFailedToLaunchClient`: the client did not signal startup after
about 99 seconds. They also contain a warning that a local registry version
GUID could not be read, but the installer log does not tie that warning to
the missing startup signal. It provides no failed Windows API name, API
return status, or description of the signal mechanism. No Player-generated
runtime log or crash dump was present. The later direct Player tests report
`0xC00000BB` but do not reach observed graphics initialization.

A minimal ordinary x64 parent/child PE now validates one standard pattern:
the parent launches the child, creates a named event, and waits while the
child opens and signals the event. The child exits and the parent verifies
its exit status. It returns the success sentinel `0x000053A1` under Wine
11.23. This is a useful baseline for standard Win32 startup signaling, not
evidence that Roblox uses a named event. No compatibility defect was found in
that test, and it did not identify the installer's signal mechanism.
Subsequent targeted loader checks are recorded above; they also did not
identify a failed API. The installer result therefore remains separate from
the direct Player exit.

## Same-prefix comparison

A minimal x64 PE launched in the same fresh Wine prefix through the same
status helper. Its entry point called `GetModuleHandleW(NULL)` and exited
with its known sentinel `0x51A7`. This confirms ordinary PE entry-point
execution and the basic process status path in that environment.

A separate ordinary PE looked for `FlsGetValue2` in `kernelbase.dll`.
Wine 11.23 did not export it. The probe then successfully used
`FlsAlloc`, `FlsSetValue`, `FlsGetValue` and `FlsFree`. The Player trace
contains the same missing-export lookup during
`RobloxPlayerBeta.dll`'s `DLL_PROCESS_ATTACH`; no matching return from that
attach call appears before process exit. A separate ordinary test DLL
performs the same lookup during its own `DLL_PROCESS_ATTACH` and completes
successfully under Wine 11.23. This shows the missing lookup alone is not
unconditionally fatal to Wine's loader. It does not show how the Player uses
the null result or whether that behavior contributes to its exit.

A broad relay trace showed the Player's `GetProcAddress` returning null,
followed by memory-protection calls, but changed the exit to `0x00000001`.
A `RelayInclude`-filtered trace on a copy-on-write prefix returned the
baseline `0xC00000BB`. In that run, `VirtualProtect` and
`NtProtectVirtualMemory` succeeded, `FlsAlloc` returned a slot, and
`LCMapStringEx` resolved. `verifier.dll` and `GPAPI.dll` load attempts
returned `STATUS_DLL_NOT_FOUND`, but initialization continued through
`winsta.dll`, whose attach callback returned success. The Player DLL's own
attach callback still has no logged return.

After the `winsta.dll` callback, a syscall-channel trace captured
`NtQuerySystemInformation` with class `0x4d` and a 4096-byte buffer; it
returned `STATUS_SUCCESS`. Wine 11.23 identifies class `0x4d` as
`SystemModuleInformationEx` and currently returns synthetic module data
([Wine source](https://github.com/wine-mirror/wine/blob/wine-11.23/dlls/ntdll/unix/system.c#L3644-L3675)).
The trace then captured `NtRaiseHardError`, whose returned status was
`STATUS_NOT_IMPLEMENTED`, followed by the Player calling
`NtTerminateProcess` with `STATUS_NOT_SUPPORTED`. The status helper later
retrieved that same process exit code.

An ordinary PE probe under Wine 11.23 confirms that the class `0x4d` query
returns `STATUS_SUCCESS` and a nonzero returned length (`0x3c2` for a 4096-byte
buffer). It does not inspect the buffer contents. A separate child PE calls
`NtTerminateProcess` with `STATUS_NOT_SUPPORTED`; the status helper retrieves
the full status successfully. These tests reproduce the API return and
status path, not the Player's reason for selecting that status.

Wine's synthetic module data could be relevant, but the trace does not
capture or inspect it. No change was made to the query result, and the
Player's decision is not attributed to either that query or the hard-error
stub. No graphics or DXGI initialization was observed.

The Player image and the shared `ntdll.dll`, `kernelbase.dll` and
`kernel32.dll` modules load. There are no Wine `err:` records and no
D3D11 or DXGI module load in the trace. Wine also logs an
`NtRaiseHardError` stub notice near exit. Its relation to the status is
unknown. The Player's entry-point execution is not established.

The comparison rules out a blanket inability to start ordinary x64 PEs in
this Wine prefix. It does not identify a Player-specific cause. No login or
gameplay was verified.

## Status-preserving attach-gap traces

Two additional Wine 11.23 relay traces used copy-on-write clones of the
clean prefix and the unchanged Player files. The first allowlisted module
resolution, memory protection, FLS, heap and virtual-memory APIs. The second
also included locale/text conversion and synchronization APIs. Both traces
preserved the Player's baseline exit code, `0xC00000BB`.

The reducer now recognizes Wine relay `Call`/`Ret` lines, which do not use
the `trace:relay:` prefix. The previous parser missed these records; this
correction changes the interpretation of earlier filtered relay traces.
Before the WinSta wrapper, the expanded trace observed repeated critical
section initialization, text conversion, locale mapping, FLS allocation,
procedure lookup, memory protection and heap calls. It observed no
allowlisted API inside the WinSta wrapper. After the wrapper, it observed one
`HeapFree` call/return pair with a `TRUE` result. The call's module/caller
cannot be attributed from the relay record. The Player attach still has no
return or wrapper end.

The earlier post-WinSta allowlist covered module resolution, memory
protection, FLS, heap/virtual memory, locale/text and synchronization. A
filesystem metadata profile added file-open and metadata exports, and a later
registry metadata profile added registry key open/create, query-metadata and
close exports. These profiles cannot observe direct user-mode code that does
not cross a selected export. Security-related APIs and system-module data
remain excluded. The traces narrow the ordinary API sequence but do not
establish that the remaining attach has no other activity. No independent
API failure or relevant Wine compatibility defect was exposed, so no fix was
added.

The seven target-thread records after the WinSta wrapper are now classified:
one `LdrAddRefDll` Wine module-channel event, the `HeapFree` call and return,
three `handle_syscall_opcode` SEH diagnostics, and one `NtRaiseHardError`
stub notice. The loader event is reference bookkeeping; the SEH records are
diagnostic output, and the stub notice is not itself a relay call/return. The
separate syscall trace already establishes the hard-error call and its
`STATUS_NOT_IMPLEMENTED` result.

A filesystem-metadata profile then checked `CreateFileW`, file-attribute,
file-enumeration and file-handle metadata APIs. It did not include file
reads/writes or registry operations. No selected file API appeared anywhere
in the attach interval; `HeapFree=TRUE` remained the only allowlisted call
after WinSta. The Player still exited with `0xC00000BB` and the executable
hash stayed unchanged. The trace collector now pipes Wine output and writes
only sanitized markers, API names and safe result classes; file paths,
arguments, pointers and module inventories are not written to the log.

## Registry metadata trace

Two strict `registry-metadata` RelayInclude traces ran in separate fresh
copy-on-write clones of the same installed-player prefix. The unchanged
Player hash matched the clean source in both runs, and both exits remained
`0xC00000BB`. Each run produced the same target-thread sequence before the
WinSta callback: two `RegOpenKeyExW` calls (one `status-success`, one
`status-0x00000002`) followed by one successful `RegCloseKey`. No allowlisted
registry API was observed inside or after the WinSta callback. That absence
only describes this RelayInclude profile; direct native calls and APIs outside
the allowlist remain unobserved.

In both runs the sanitizer aggregated 1,362 unclassified target-thread log
records before WinSta, 2 inside its callback, and 0 after. These are counts of
omitted Wine records, not API calls. No Relay record outside the selected
allowlist reached the pipe because Wine filters those records through
`RelayInclude`; this does not prove that unselected APIs or direct native
calls did not occur.

Microsoft documents `RegOpenKeyExW` as returning a nonzero Win32 error when
opening fails and gives `ERROR_FILE_NOT_FOUND` as the ordinary “key not found”
case ([RegOpenKeyExW](https://learn.microsoft.com/en-us/windows/win32/api/winreg/nf-winreg-regopenkeyexw)).
`0x2` is `ERROR_FILE_NOT_FOUND` in Microsoft's system error table
([system error codes](https://learn.microsoft.com/en-us/windows/win32/debug/system-error-codes--0-499-)).
The sanitized trace does not retain the key path, so it cannot establish
whether the Player expected that key to exist.

Two ordinary Windows x64 probes validate the selected APIs under Wine 11.23.
The first opens and creates an existing benign `HKCU` key, calls
`RegQueryInfoKeyW` without requesting metadata output, and closes the handles;
it also verifies that opening a deliberately absent key returns `0x2`. The
second performs open, metadata-query, close and missing-key checks inside a
test DLL's `DLL_PROCESS_ATTACH`. Both reach their success sentinels. This
confirms the trace allowlist and expected Wine behavior, but it does not
reproduce a compatibility defect or explain the Player's termination.

The new collector option `--relay-profile registry-metadata` applies a
second allowlist before writing logs. Calls outside the selected profile are
reduced to per-attach-phase counts; raw names, registry paths, values,
arguments and pointers are omitted. The ordinary DLL-attach probe verifies
that the selected registry names and normalized return statuses survive this
sanitization.

`tools/summarize_syscalls.py` extracts the allowlisted call sequence from the
sanitized trace. It automatically selected the thread that queried class
`0x4d` (`014c`) and emitted the query status, hard-error return status and
requested termination status while omitting pointer values. A synthetic-trace
test verifies that pointer-like fixture data does not leak into its output.
The normal startup PE trace has no `0x4d` query and therefore is not mistaken
for the Player trace by automatic selection.

## Reproduction

Build the probes and helper, then run the same-prefix comparison:

```sh
make startup-probes
python3 tools/compare_player_probe.py \
  --wine /path/to/wine \
  --prefix /path/to/clean-prefix \
  --player /path/to/RobloxPlayerBeta.exe \
  --output /tmp/roblox-startup-comparison
```

Use an initialized prefix without DXVK or the project bridge configured.
The command does not install or modify Roblox binaries. It captures Wine
module, loader, process and exception diagnostics, and writes redacted local
traces and a path-free comparison summary.

The registry result does not account for the still-active Player DLL attach.
No sampled Player launch was performed. `perf`, `bpftrace`, `trace-cmd` and
`uftrace` are absent in this CachyOS workspace. General perf samples can
contain instruction pointers or callchains, while aggregate counters cannot
identify Windows API boundaries. A safe sampling method was not established,
so there is no sampled exit status to compare with the baseline. The next
experiment, the controlled comparison with Wine 11.22, is complete. Both
releases returned the same status in three Player runs, so further Wine
version testing is paused until a concrete new hypothesis exists. Details
are in [STARTUP_COMPARISON.md](STARTUP_COMPARISON.md). The observed
module-information payload remains outside this investigation. No shim has
been added to this project.
