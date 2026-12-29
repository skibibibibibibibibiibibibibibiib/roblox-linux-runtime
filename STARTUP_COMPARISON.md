# Player startup comparison

## The Player's exit message

The Player's second-to-last recorded call is
`NtRaiseHardError(0x50000018, 4, 3, ...)`. The status is
`STATUS_SERVICE_NOTIFICATION` (`0x40000018`) with the override-error-mode bit
(`0x10000000`): a request for the system to show a message box, with the text
and caption as the first two parameters. Wine 11.23 implements the call as a
stub that discards them.

With `patches/wine/0002-ntdll-report-service-notification-hard-errors.patch`
applied to Wine 11.23 (`6a4bd25bb98dd0a840bef4a5ee8e8f4e07f3a987`), the stub
logs both strings and still returns `STATUS_NOT_IMPLEMENTED`. The unmodified
Player 0.751.0.7511608 was run from three fresh Wine-only prefixes. All three
runs gave the same result:

```text
err:ntdll:report_hard_error_string caption: Version Error
err:ntdll:report_hard_error_string text: Wine is not supported.
windows_exit_code=0xc00000bb
```

| File | SHA-256 |
|---|---|
| `RobloxPlayerBeta.exe` | `b82d9f36dfe25701631443b8f099934b19e8fc89fa173d4be513dd4c6ea26a62` |
| `RobloxPlayerBeta.dll` | `46aa15089348e40bdac9914c300d8c082204f940ed7005e010a1b1221af8c152` |

Both files came from Roblox's own CDN and their packages matched its manifest.
This is a different Player build from the one in the earlier sections
(`9f0cc3e6...`). The exit status and call arguments are the same, but the
message was not read from that older build. These runs used a headless
container without a GPU; the exit happens before graphics initialization.

Static structure explains why this happens inside a DLL attach:

- `RobloxPlayerBeta.exe` imports one DLL, `RobloxPlayerBeta.dll`.
- That DLL's entry point lies in a 15 MB `.byfron` section of an 18 MB file,
  which identifies it as the Hyperion module.
- The EXE's `.text` section is flagged neither readable nor executable on
  disk, and its entry point is in a 20-byte `tempest` section. Roblox's own
  code is therefore not expected to run until the module has initialized.

`STATUS_NOT_SUPPORTED` is thus the intended result of a platform check. How
the module recognizes Wine was not investigated, and hiding Wine from it would
circumvent the anti-cheat, which is out of scope.

## Wine version comparison selection

Before testing, WineHQ's release sequence confirmed that Wine 11.22 is the
release immediately before 11.23: 11.22 was released November 13, 2026, and
11.23 was released November 27, 2026 ([11.22](https://www.winehq.org/news/-18),
[11.23](https://www.winehq.org/news/2026112701)). The upstream source refs
were resolved directly from Wine's Git repository before checkout:

| Release | Upstream tag | Peeled source commit |
|---|---|---|
| Wine 11.23 | `wine-11.23` | [`6a4bd25bb98dd0a840bef4a5ee8e8f4e07f3a987`](https://gitlab.winehq.org/wine/wine/-/commit/6a4bd25bb98dd0a840bef4a5ee8e8f4e07f3a987) |
| Wine 11.22 | `wine-11.22` | [`9f8c4ae4d35c7ff4153267aba9618c026f5f5583`](https://gitlab.winehq.org/wine/wine/-/commit/9f8c4ae4d35c7ff4153267aba9618c026f5f5583) |

The bounded comparison uses vanilla source builds of both revisions with the
same configure flags and host toolchain. This avoids comparing the existing
CachyOS package with a differently packaged comparison build. The checked-out
source heads matched the peeled tag revisions before either build or test.

## Controlled Wine 11.22 versus 11.23 result

Both exact upstream revisions were built from source on the same host with
`./configure --enable-archs=x86_64 --disable-tests` and `make install`. The
install prefix was the only configure value that differed. Build scheduling
used `make -j16` for 11.22 and `make -j12` for 11.23 while the builds ran
concurrently. Wine reported `wine-11.22` and `wine-11.23` after installation.

All six Player test prefixes and both PE-control prefixes were independent
Btrfs copy-on-write clones of the same installed-player Wine-only prefix.
Before launch, every clone had identical `user.reg` and `system.reg` files,
and exactly one Player at the same relative location. The Player's SHA-256
was `9f0cc3e6c190656395700eedf7d548692d3c2b4d7dacc37d15640c138c6f30d6` in
the source prefix and every test clone. The clean source prefix had no bridge
payload and no DXVK D3D11/DXGI overrides. The existing collector removed
bridge, DXVK, Vulkan and DLL-override environment settings for every launch.
All launches used the same `-app` argument through `process-status.exe`.

The comparison used `WINEDEBUG=-all`; no loader/API trace, call stack,
instruction address, module inventory or argument data was collected. The
status helper reported only whether process creation succeeded and the full
Windows exit code. The same x64 startup PE was the ordinary control on each
release; its expected entry-point sentinel is `0x000051A7`.

| Upstream Wine source | PE control | Player run 1 | Player run 2 | Player run 3 |
|---|---|---|---|---|
| 11.22, `9f8c4ae4d35c7ff4153267aba9618c026f5f5583` | Created; `0x000051A7` | Created; `0xC00000BB` | Created; `0xC00000BB` | Created; `0xC00000BB` |
| 11.23, `6a4bd25bb98dd0a840bef4a5ee8e8f4e07f3a987` | Created; `0x000051A7` | Created; `0xC00000BB` | Created; `0xC00000BB` | Created; `0xC00000BB` |

The ordinary PE reached its entry point and returned the expected sentinel on
both releases. Every Player run created a process and returned
`0xC00000BB`. The failure is therefore not specific to Wine 11.23 relative
to the immediately preceding upstream release. This comparison does not
identify a shared Wine incompatibility or the Player's reason for terminating.
It did not observe graphics initialization or a window; prior lightweight
records still place the known failure before graphics initialization. No
login or gameplay was reached. Do not test further Wine versions without a
new, concrete hypothesis.

## Focused Wine 11.22 to 11.23 source review

The upstream diff was reviewed only for ordinary loader/runtime behavior
overlapping the sanitized startup record. One memory-management cluster was
a plausible test candidate: [`17e0faedd9b42bee30b256f9967e820fbe1e3f3c`](https://gitlab.winehq.org/wine/wine/-/commit/17e0faedd9b42bee30b256f9967e820fbe1e3f3c),
with related page-protection bookkeeping commits
[`571d2d4de775300a052a1a0b411aee90ec11fa4a`](https://gitlab.winehq.org/wine/wine/-/commit/571d2d4de775300a052a1a0b411aee90ec11fa4a),
[`95660a2a299189a833ec59624a6dd307728f7ba3`](https://gitlab.winehq.org/wine/wine/-/commit/95660a2a299189a833ec59624a6dd307728f7ba3),
[`ae05386f5cc5198a68ed94e3ee0449404e8bafea`](https://gitlab.winehq.org/wine/wine/-/commit/ae05386f5cc5198a68ed94e3ee0449404e8bafea),
[`63c63c79b5643c856619ad3ea2a1c33905f36b13`](https://gitlab.winehq.org/wine/wine/-/commit/63c63c79b5643c856619ad3ea2a1c33905f36b13),
and [`a50195ea52d7c03bb23510f9cd44eabe97d6a073`](https://gitlab.winehq.org/wine/wine/-/commit/a50195ea52d7c03bb23510f9cd44eabe97d6a073).
The changes clear protection bookkeeping on decommit and initialize full
protection values on commit. This overlaps the observed `VirtualProtect` /
`NtProtectVirtualMemory` API family, but the sanitized Player evidence does
not establish a `MEM_DECOMMIT` or recommit call.

The ordinary x64 PE at
[`tests/windows_memory_decommit_probe.c`](tests/windows_memory_decommit_probe.c)
reserves two pages, commits one as read/write, changes it to read-only,
decommits it, checks only that `VirtualQuery` reports `MEM_RESERVE`, commits
again as read/write, and checks committed state and requested protection.
It deliberately does not inspect `Protect` for a reserved page: Microsoft's
`MEMORY_BASIC_INFORMATION` reference says that member is undefined in that
state. The documented `VirtualFree` contract says decommit returns pages to
reserved state, and `VirtualAlloc` commits a reserved range with the requested
protection ([VirtualFree](https://learn.microsoft.com/en-us/windows/win32/api/memoryapi/nf-memoryapi-virtualfree),
[VirtualAlloc](https://learn.microsoft.com/en-us/windows/win32/api/memoryapi/nf-memoryapi-virtualalloc),
[MEMORY_BASIC_INFORMATION](https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-memory_basic_information)).

The same PE ran through the status helper using separate fresh copy-on-write
clones of the same prefix; the registry files matched byte-for-byte before
launch. Both exact Wine builds returned the success sentinel:

| Wine build | Windows PE exit status | Result |
|---|---:|---|
| 11.22, `9f8c4ae4d35c7ff4153267aba9618c026f5f5583` | `0x000052A1` | Documented sequence passed |
| 11.23, `6a4bd25bb98dd0a840bef4a5ee8e8f4e07f3a987` | `0x000052A1` | Documented sequence passed |

Both runs used the same PE, SHA-256
`8efb969239f2e63198ef914d1ce45fac780fb587b056b9a7f98f030b760ab6c7`.

This test found no reproducible API difference and no demonstrated defect.
It also cannot connect this sequence to the Player. No Roblox rerun was
performed because the candidate did not establish a different behavior or a
credible connection to the recorded startup.

Rebuild and run the test under an installed Wine build with:

```sh
make build/windows-memory-decommit-probe.exe build/process-status.exe
WINE=/path/to/wine make startup-probe-test
```

For the two-version comparison, use a separate fresh prefix for each Wine
build and invoke `tools/player_trace.py` with the PE as `--target`,
`build/process-status.exe` as `--helper`, and `--wine-debug=-all`. The recorded
run used `--target build/windows-memory-decommit-probe.exe` and returned the
full Windows exit code through that helper.

Other reviewed ordinary-runtime changes did not produce a candidate tied to
the evidence: [`ed499039df0acfca5fb3551b11de09c7a348e2b6`](https://gitlab.winehq.org/wine/wine/-/commit/ed499039df0acfca5fb3551b11de09c7a348e2b6)
factors the x86-64 syscall-opcode handler without changing its register/frame
operations; the recorded `handle_syscall_opcode` lines are SEH diagnostics,
not evidence of an API behavior change. The loader change
[`f45ae241718fce3b8ca3d205ee5dba3a5855d148`](https://gitlab.winehq.org/wine/wine/-/commit/f45ae241718fce3b8ca3d205ee5dba3a5855d148)
marks the host `ntdll.so` as `RTLD_NODELETE`; no observed loader unload or
reinitialization event connects it to the Player. The wineboot registry-close
fix [`db9ff3bea1432ca1793297101067d46bb51ec732`](https://gitlab.winehq.org/wine/wine/-/commit/db9ff3bea1432ca1793297101067d46bb51ec732)
is prefix initialization, outside the Player attach. The unnamed-object path
helper change [`673e09be718dbc55517872a325ddbaf12f56ea3f`](https://gitlab.winehq.org/wine/wine/-/commit/673e09be718dbc55517872a325ddbaf12f56ea3f)
has no matching selected file/path event in the sanitized trace. Neither
change provides a credible connection to this Player failure.
Security-related source areas were excluded.

The 11.22-to-11.23 version-difference investigation is closed. Do not pursue
this page-protection candidate, run another Wine version sweep, or add more
tracing without new direct evidence that changes the hypothesis.

## Existing installer startup diagnostic

The previously existing Wine-only prefix records were checked for ordinary
Roblox log files, crash dumps and installer output; no new Wine tracing was
enabled for this review. Two
distinct logs produced by the official installer were present. Both identify
Wine 11.23 and contain the installer warning `Failed to read version GUID
from local registry`, followed by the application-provided critical message
`InstallerFailedToLaunchClient`: the client did not signal startup. The two
watchdog intervals were approximately 99.1 and 97.7 seconds. Paths and other
arguments are not retained here. The registry warning is not established as
the cause; the log names no failed API, return status or signal mechanism.

No Player-generated runtime log or crash dump was present in the inspected
prefixes. The later status-only Wine comparisons independently show that the
Player process was created and exited with `0xC00000BB` before graphics
initialization. Existing Wine loader/SEH summaries are instrumentation output,
not an application-provided explanation.

To test one ordinary, documented startup-signalling pattern without assuming
it is Roblox's protocol, the new parent/child PE pair in
[`tests/windows_startup_handshake.c`](tests/windows_startup_handshake.c)
uses `CreateProcessW`, a named event created by the parent and opened/signaled
by the child, then waits for that event and the child's exit. Under Wine 11.23
the parent returned `0x000053A1`, its success sentinel. This verifies that
basic Win32 process creation and named-event signalling work in this control.
The probe follows the documented [CreateProcessW](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-createprocessw),
[CreateEventW](https://learn.microsoft.com/en-us/windows/desktop/api/synchapi/nf-synchapi-createeventw),
[OpenEventW](https://learn.microsoft.com/en-us/windows/win32/api/synchapi/nf-synchapi-openeventw),
[SetEvent](https://learn.microsoft.com/en-us/windows/win32/api/synchapi/nf-synchapi-setevent),
and [WaitForSingleObject](https://learn.microsoft.com/en-us/windows/win32/api/synchapi/nf-synchapi-waitforsingleobject)
contracts.
It does not reproduce the installer's unidentified signal mechanism and does
not establish why the Player failed to signal. No Player launch was repeated.

No API incompatibility was reproduced. Further Player startup probing is
paused: do not infer a registry or event defect from this message or add more
tracing. Resume only if an unchanged launch or reliable public documentation
identifies an ordinary API and its expected result. The installer diagnostic
is useful for locating the failure at its startup hand-off, but it does not
move the Player toward its interface.

For a reproducible status-only run, build both source tags as above, make
independent copy-on-write prefix clones from the same installed-player base,
then run the following once for the PE control and three times for the Player
with a new prefix and output directory each time:

```sh
python3 tools/player_trace.py \
  --wine "$WINE_ROOT/bin/wine" \
  --prefix "$TEST_PREFIX" \
  --target "$TARGET_EXE" \
  --helper build/process-status.exe \
  --wine-debug=-all \
  --output "$RESULT_DIR"
```

For the PE control, add `--expected-exit-code 0x51a7`. The helper appends the
same `-app` argument for both target types. The collector writes only a
sanitized summary and status marker; it does not save raw Wine output.

## Same-prefix results

Wine 11.23 ran the unchanged Player and two ordinary x64 PE probes in the
same fresh Wine prefix, using the same process status helper and
`+module,+loaddll,+seh,+process` diagnostics. A follow-up DLL-attach probe
ran separately in a temporary prefix under the same Wine 11.23 build.

| Target | Process / image | Entry point | Windows exit code | Relevant observation |
|---|---|---|---|---|
| Official Player | Created / loaded | Not established | `0xC00000BB` | No D3D11 or DXGI load; one missing `FlsGetValue2` lookup |
| Minimal startup probe | Created / loaded | Confirmed by its sentinel exit | `0x000051A7` | `GetModuleHandleW(NULL)` succeeded |
| FLS probe | Created / loaded | Confirmed by its encoded result | `0x000051A7` | `FlsGetValue2` lookup absent; ordinary FLS operations passed |
| DLL-attach probe | Created / loaded | Confirmed by its sentinel exit | `0x51B7` sentinel (low byte observed) | Separate prefix; DLL process attach completed after the same missing lookup |

All three same-prefix traces show `ntdll.dll`, `kernelbase.dll` and
`kernel32.dll` loading in the target thread. Neither ordinary probe loaded
D3D11 or DXGI. The status helper returned its own success status after
retrieving each same-prefix target's full Windows exit code.

The minimal startup probe calls `GetModuleHandleW(NULL)` from its entry
point, then exits with `0x51A7` if the call succeeds. This confirms that
Wine can create, load and execute an ordinary x64 PE in the same prefix.
It rules out a blanket failure to start every x64 Windows executable and
rules out a blanket failure of the shared core runtime modules.

The FLS probe resolves `FlsGetValue2` dynamically from `kernelbase.dll`.
On Wine 11.23 the lookup returns no export. It then verifies
`FlsAlloc`, `FlsSetValue`, `FlsGetValue` and `FlsFree`, and exits with
`0x51A7` when those standard FLS operations succeed. The Windows
[`FlsGetValue` API](https://learn.microsoft.com/en-us/windows/win32/api/fibersapi/nf-fibersapi-flsgetvalue)
is documented. The Microsoft-maintained Windows SDK headers also declare
`FlsGetValue2` in `fibersapi.h` when `_WIN32_WINNT >= _WIN32_WINNT_WIN10`
([header](https://github.com/microsoft/win32metadata/blob/0a23c13af1db90043d98f5824f42802332ff113e/generation/WinSDK/RecompiledIdlHeaders/um/fibersapi.h#L88-L96)).
That compile-time guard does not establish its runtime availability on every
Windows 10 version or the Player's dependency on it. The probe makes no claim
about the full Windows runtime contract for the export.

## DLL process-attach follow-up

In the Player trace, Wine logs the missing `FlsGetValue2` lookup between the
`PROCESS_ATTACH` call for `RobloxPlayerBeta.dll` and the later exit. No
matching `MODULE_InitDLL ... RETURN` for that Player DLL appears before the
process ends. This locates the lookup during that DLL's process-attach work;
it does not identify what the Player does with the null result.

The new ordinary PE test loads a small test DLL. That DLL performs the same
dynamic `FlsGetValue2` lookup from its own `DllMain` during
`DLL_PROCESS_ATTACH`, records whether the export was found, and returns
success. The executable then reads the observation and exits with sentinel
`0x51B7` when the export is absent. Direct Wine process status exposes the
low byte; the test observed `0xB7`. On Wine 11.23 that matches the
missing-export sentinel, so an ordinary DLL can complete process attach
after this lookup. This
rules out the missing lookup being unconditionally fatal to Wine's loader;
it does not establish that the Player handles its missing result safely.

The probe does not call `FlsGetValue2` when absent and does not change the
Player or Wine installation. It tests the lookup and loader continuation
only.

## Relay trace follow-up

A same-prefix `+relay,+module,+loaddll,+seh` trace shows the Player's
`KERNEL32.GetProcAddress(..., "FlsGetValue2")` returning `NULL`. Wine then
logs calls to `VirtualProtect` and `NtProtectVirtualMemory`. The trace
therefore shows control continuing after the lookup into later API calls;
no call through the missing pointer is visible before those logged calls.
It does not show whether the Player later uses the null result or which
later operation prevents attach from returning.

Relay instrumentation changed the observed Player exit to `0x00000001`,
with one Wine `err:` record and no `NtRaiseHardError` stub notice. Repeating
the same prefix with the lighter module, loader, exception and process trace
returned the usual `0xC00000BB`, with no Wine `err:` record and the hard-error
stub notice present. Treat the relay run as call-sequence evidence only; its
exit status is not a baseline result. The differing statuses do not establish
that `NtRaiseHardError` causes either result.

## Filtered relay follow-up

Wine 11.23 supports a semicolon-separated `RelayInclude` value under
`HKCU\Software\Wine\Debug`; the relay implementation reads that list and
filters function tracing by DLL and export name
([Wine 11.23 relay source](https://github.com/wine-mirror/wine/blob/wine-11.23/dlls/ntdll/relay.c#L147-L217)).
I set the filter only in a copy-on-write clone of the clean prefix. SHA-256
checks confirmed that the Player EXE and DLL in the clone matched those in
the source prefix.

The narrow filtered run returned the baseline `0xC00000BB`, logged no Wine
`err:` records and included 130 relay call/return records in the target
thread. Its measured launch time was 0.18 seconds versus 0.14 seconds for
the light trace in this run; these timings are trace overhead observations,
not performance benchmarks.

The trace establishes the following calls and results after the missing
lookup:

- `GetProcAddress("FlsGetValue2")` returned `NULL`.
- `VirtualProtect` returned `TRUE` for both protection changes; its nested
  `NtProtectVirtualMemory` calls returned `STATUS_SUCCESS`.
- A later `FlsAlloc` call from the Player DLL returned slot 3.
- `GetProcAddress("LCMapStringEx")` returned a non-null address.
- Dynamic attempts to load `verifier.dll` and `GPAPI.dll` returned
  `STATUS_DLL_NOT_FOUND`; the process continued through further DLL
  initialization. Their relevance is not established.
- The loader logged the `winsta.dll` process-attach wrapper ending. This
  relay trace does not include the direct callback return value. The outer
  `RobloxPlayerBeta.dll` attach has no logged return.

After the `winsta.dll` callback, the trace records `NtRaiseHardError`, then
the Player exits with `0xC00000BB`. A standalone Wine-only PE test calls
`NtRaiseHardError` with the same argument shape and reports the return value;
Wine 11.23 returns `0xC0000002` (`STATUS_NOT_IMPLEMENTED`). The Wine 11.23
implementation explicitly returns that status
([source](https://github.com/wine-mirror/wine/blob/wine-11.23/dlls/ntdll/unix/system.c#L4487-L4495)).
That differs from the Player's exit status. It still does not rule out the
Player reacting to the stub result, so the call is not declared irrelevant
or causal.

## Syscall-channel comparison

To observe native API names and return statuses without relay interception, I
ran the Player, startup probe and FLS probe on a copy-on-write clone of the
clean prefix with `+syscall,+module,+loaddll,+seh,+process`. The Player still
returned `0xC00000BB`, with no Wine `err:` records. The ordinary startup PE
still returned its `0x51A7` sentinel and the FLS probe passed. The Player log
was about 4 MB and took 1.36 seconds, so the timing is an instrumentation
observation rather than a benchmark.

The target thread's final named calls were:

1. `NtQuerySystemInformation(0x4d, ..., 0x1000, ...)` returned
   `STATUS_SUCCESS`.
2. `NtRaiseHardError(0x50000018, 4, 3, ..., 0, ...)` returned
   `STATUS_NOT_IMPLEMENTED`.
3. `NtTerminateProcess((HANDLE)-1, 0xC00000BB)` was called. The call has no
   return record because it terminates the current process; the separate
   status helper then retrieved `0xC00000BB`.

Wine 11.23 maps information class `0x4d` to `SystemModuleInformationEx` and
returns synthetic module information for it
([Wine source](https://github.com/wine-mirror/wine/blob/wine-11.23/dlls/ntdll/unix/system.c#L3644-L3675)).
An ordinary PE probe issuing the same class and buffer size returns
`STATUS_SUCCESS` with a nonzero returned length (`0x3c2`). It does not read
the module entries. A separate ordinary child calling `NtTerminateProcess`
with `STATUS_NOT_SUPPORTED` also lets the status helper retrieve the full
status. These tests establish the syscall result and status propagation, not
why the Player chooses to terminate.

The observed syscall sequence does not show a failed return from the module
query. The hard-error stub's return differs from the process status, and the
Player explicitly supplies the latter to `NtTerminateProcess`. The module
payload could be relevant, but it was not captured or inspected. Because it
describes kernel modules and may affect security decisions, no project code
will change it to influence the Player. No compatibility patch is justified
by this trace.

`tools/summarize_syscalls.py` turns the sanitized syscall log into a small
JSON record. It selects the first thread that queries class `0x4d` and only
emits syscall names, query class, returned statuses, and the requested exit
status for a current-process termination. It drops all pointer arguments,
including the module query buffer. On the captured Player trace it selected
thread `014c` and reported the successful query, `NtRaiseHardError` returning
`0xc0000002`, and `NtTerminateProcess` being called with `0xc00000bb`. Log line
numbers preserve record order; Wine's text trace provides no call timestamps.
The ordinary startup probe trace contains no class `0x4d` request, so the
summarizer refuses automatic Player-thread selection on that baseline log.

Unit coverage uses a synthetic trace with distinctive pointer values and
checks that none appear in the JSON output. Run it with:

```sh
python3 tests/summarize_syscalls_test.py
python3 tools/summarize_syscalls.py /path/to/sanitized-wine-loader-seh.log
```

The summary is a diagnostic aid, not new evidence of causality. It does not
read system-module data, change Wine behavior, or change the Player.

## Attach-boundary reduction

`tools/compare_attach_gap.py` compares the saved, redacted trace summaries
with the light Player exit status and pairs same-thread
`MODULE_InitDLL` call/return markers. It emits only attach boundaries, the
callback return result when Wine logs it, a count of later target-thread
records, and an allowlisted ordinary API sequence. It never prints Wine
arguments, pointer values, raw records or paths. Return values are omitted
except for `HeapFree`, whose documented Boolean result is reduced to
`true`/`false`/`other` counts. Its synthetic regression test covers both
Wine relay record formats, attach pairing, status parity and pointer
omission; `make test` runs it.

The reducer confirms that Wine 11.23's syscall-channel trace contains a
`winsta.dll` `MODULE_InitDLL` return value of `1` on the Player thread. The
filtered relay traces show `process_attach` wrapper start/end markers, but
those markers alone are not evidence of the callback's return value. The
separate syscall-channel trace remains the source for the successful WinSta
callback result. In both new relay summaries the Player status remains
`0xC00000BB`; `RobloxPlayerBeta.dll` has no attach return or wrapper end.

### Relay parser correction and expanded allowlists

Wine 11.23 emits relay calls as `<thread>:Call module.Export(...)` and
returns as `<thread>:Ret module.Export() ...`; these records do not carry the
`trace:relay:` prefix used by other Wine channels. The earlier reducer only
accepted the prefixed form and therefore undercounted calls. The parser now
accepts both formats. A synthetic test exercises the actual Wine format and
checks that arguments and pointer-like return values never reach the summary.

The diagnostic filters were expanded in two steps, each run in a
copy-on-write clone of the clean Wine prefix with the unchanged Player files.
The `memory` profile includes module resolution, memory protection, FLS, heap
and virtual-memory calls. The `runtime` profile adds locale/text conversion
and synchronization calls. Both runs preserved the light baseline exit code
`0xC00000BB`.

| Profile and interval | Allowlisted calls / returns | Safe result retained |
|---|---|---|
| `memory`, outer attach before WinSta | `FlsAlloc` 3/3; `GetProcAddress` 11/11; `GetProcessHeap` 1/1; `VirtualProtect` 6/6; `NtProtectVirtualMemory` 6/6; `HeapFree` 1/1 | `HeapFree` returned `TRUE` |
| `memory`, inside WinSta attach | None in the profile | None |
| `memory`, after WinSta wrapper end | `HeapFree` 1/1 | `HeapFree` returned `TRUE` |
| `runtime`, outer attach before WinSta | `InitializeCriticalSectionEx` 92/92; `MultiByteToWideChar` 10/10; `WideCharToMultiByte` 18/18; `FlsAlloc` 3/3; `GetProcAddress` 11/11; `GetProcessHeap` 1/1; `VirtualProtect` 6/6; `NtProtectVirtualMemory` 6/6; `LCMapStringEx` 4/4; `HeapFree` 1/1 | The one pre-WinSta `HeapFree` returned `TRUE` |
| `runtime`, inside WinSta attach | None in the profile | None |
| `runtime`, after WinSta wrapper end | `HeapFree` 1/1 | `HeapFree` returned `TRUE` |

No allowlisted locale or synchronization call was seen inside the WinSta
wrapper or after it. Each log contains seven target-thread records after the
wrapper end. Besides the `HeapFree` call/return pair, the five records are:
one Wine module-channel `LdrAddRefDll` event (loader reference bookkeeping),
three `handle_syscall_opcode` SEH diagnostic records, and one
`NtRaiseHardError` stub notice. The SEH entries are diagnostics, not relay
API call records. The stub notice is not itself a call/return record; the
earlier syscall trace independently recorded the call and its
`STATUS_NOT_IMPLEMENTED` result. The after-WinSta `HeapFree` caller cannot be
identified from these records, so it is not attributed to RobloxPlayerBeta.dll
specifically.

These are API-name/call-count observations, not proof that the calls were
made by the Player module. The filtered records do not expose arguments or
most return values. At this stage the profile did not include file, registry,
environment, process-identity, module-name/load or network APIs. Later file
and registry metadata profiles are described below. Security/debug/cryptography
calls and system-module data remain out of scope. Direct user-mode code that
does not cross an allowlisted Wine export is also invisible. Therefore the
trace narrows, but does not close, the attach gap.

No concrete compatibility defect was found in the expanded interval. The
only retained post-WinSta result is `HeapFree=TRUE`, which does not establish
an API discrepancy. No specific failure candidate emerged for a new ordinary
PE reproduction, and no Wine fix or shim was added. The missing
`FlsGetValue2` lookup and the independently reproduced hard-error stub remain
separately observed but unlinked to the Player's decision.

### Filesystem metadata profile

One additional profile selected ordinary file-open, attribute, enumeration
and handle-metadata APIs: `CreateFileW`, `GetFileAttributesW`,
`GetFileAttributesExW`, `FindFirstFileW`, `FindFirstFileExW`,
`FindNextFileW`, `FindClose`, `GetFileInformationByHandle`,
`GetFileInformationByHandleEx`, and `GetFileSizeEx`. It did not include file
read/write APIs, registry APIs or file-content data. The profile ran in a
fresh copy-on-write clone of the clean prefix. The unmodified Player's hash
matched the existing copies before and after the run.

The Player again exited with `0xC00000BB`. No selected filesystem API was
observed before, inside or after the WinSta wrapper. The only post-wrapper
allowlisted call remained `HeapFree`, returning `TRUE`. The same five
non-relay records remained: one loader bookkeeping trace, three SEH
diagnostic records and the hard-error stub notice. This pass did not expose a
filesystem compatibility failure, so an independent filesystem PE
reproduction or Wine fix was not warranted. The profile covers only the
listed Win32 exports; it does not prove that no direct native file syscall or
unselected filesystem API occurred.

### Registry metadata profile

Two strict registry metadata runs used separate fresh copy-on-write clones
from the same clean prefix. Both preserved the unchanged Player's
`0xC00000BB` exit and the same executable hash. Each run recorded two
`RegOpenKeyExW` calls before WinSta (one success and one return status
`0x00000002`) followed by one successful `RegCloseKey`. No allowlisted
registry API was recorded inside or after the WinSta callback. The result
sequence matched across runs; no registry call was attributed to the
incomplete Player attach.

The strict sanitizer also counted 1,362 unclassified target-thread log
records before WinSta, 2 inside its callback, and 0 after it in each run.
Those are counts of omitted Wine records, not API calls. No Relay record
outside the selected allowlist reached the pipe in these runs; because
`RelayInclude` filters those records by design, this does not prove that no
unselected API or direct native call occurred. The counts expose diagnostic
noise without adding its payloads to the saved logs.

Microsoft's `RegOpenKeyExW` documentation shows `ERROR_FILE_NOT_FOUND` as the
normal missing-key case and says `RegOpenKeyEx` does not create an absent key
([API reference](https://learn.microsoft.com/en-us/windows/win32/api/winreg/nf-winreg-regopenkeyexw)).
Microsoft's error table defines `ERROR_FILE_NOT_FOUND` as `2`
([system error codes](https://learn.microsoft.com/en-us/windows/win32/debug/system-error-codes--0-499-)).
The saved Player trace omits the registry key path, so the exact key and
whether the caller expected it to exist are unknown. This status is not
evidence of a Wine defect by itself.

`make startup-probe-test` now runs two ordinary x64 PEs. The direct probe
opens and creates an existing benign Wine key, queries key metadata with all
metadata output pointers null, closes each handle, and verifies that a
deliberately absent key returns `0x2`. The second PE imports a test DLL that
performs open, metadata-query, close and missing-key checks during
`DLL_PROCESS_ATTACH`. Both reached their expected success sentinels under
Wine 11.23. A separate sanitized RelayInclude trace of that DLL attach
retained only `RegOpenKeyExW`, `RegQueryInfoKeyW`, `RegCloseKey`, and their
normalized status results; it discarded the key names, arguments and pointers.
This verifies the selected trace path and expected Wine behavior, not a
Player compatibility defect.

The collector now takes `--relay-profile registry-metadata` and applies the
same export allowlist after Wine output reaches the pipe. Relay records for
other APIs are omitted before any trace file is written. Other omitted
target-thread records are represented only by counts grouped around the
WinSta attach boundary. A missing allowlisted record still does not prove
that the corresponding API or a direct native call did not occur.

### Bounded execution-sampling decision

The CachyOS workspace has no `perf`, `bpftrace`, `trace-cmd` or `uftrace`
executable. The Arch repository packages `perf`, but it is not installed;
this workspace has no passwordless package-install privileges. The kernel
reports `perf_event_paranoid=2` here.

General `perf` sampling is not a safe fit for this question: useful profile
records may include instruction pointers, callchains, register state or stack
bytes, all explicitly excluded by this investigation
([`perf_event_open(2)`](https://man.archlinux.org/man/perf_event_open.2.en)).
Aggregate counter mode could avoid those records, but it reports totals such
as cycles or task time and cannot identify which Windows API boundary ran.
Uprobes can be attached to a chosen object-file offset, but that requires
selecting and locating exact Wine code offsets first
([kernel uprobe documentation](https://www.kernel.org/doc/html/v7.4/trace/uprobetracer.html)).
That would add another API-specific probe and would not improve on the
status-preserving RelayInclude evidence already collected.

No sampled Player launch was performed. Therefore there is no sampled-versus-
unsampled status comparison and no new evidence about the attach. The
unsampled fresh-prefix baseline remains `0xC00000BB`; this does not establish
how sampling would affect it. No compatibility defect or Player progress was
found through this route.

The status-only Wine 11.22/11.23 comparison above completed with the same
result for all six Player launches and both ordinary PE controls. This rules
out only a regression specific to that adjacent release pair; it does not
identify a shared Wine incompatibility. No further Wine version tests are
planned without a concrete hypothesis. The next step is a source review
limited to ordinary loader/runtime behavior already present in the sanitized
startup record, followed by a focused PE control only if a specific candidate
emerges. Player internals and security decisions remain out of scope.

The final repeat used only `+relay,+module`, without `+loaddll`; the target
thread was identified from the Player attach marker. This avoided collecting
a DLL inventory. That minimal run therefore did not measure graphics module
loads. Earlier light loader traces still showed no D3D11 or DXGI load before
the same exit status. It also omitted `+seh`, so its saved trace did not name
the three SEH diagnostics; this does not change the classification from the
earlier saved traces or imply those events were absent.

For this run, Wine output was captured through a pipe and sanitized before
any log file was written. Saved logs keep only the target thread under a
fixed local label, the two known attach boundaries, allowlisted API names,
safe result classes and diagnostic event names. Call arguments, pointers,
file paths, module inventories, registry data and other thread records are
discarded. The reducer test verifies the safe result classes; a separate
sanitizer test checks that file paths, handles, pointers and unrelated module
names do not reach the saved log.

The independent ordinary FLS probes still establish only that Wine 11.23
does not resolve `FlsGetValue2`, while ordinary FLS operations and a separate
DLL attach succeed. The hard-error probe independently reproduces Wine's
`STATUS_NOT_IMPLEMENTED` result. No reliable Windows runtime contract or
causal connection to the Player's exit was established for either
observation. No Wine fix is justified.

## Player trace details

### Targeted CRT load check

A later bounded Wine 11.23 launch used the same unchanged Player in a
copy-on-write clone of the Wine-only prefix, with bridge and DXVK absent.
The collector enabled the loader channel but persisted only the sanitized
summary and filtered output. The Windows status remained
`0xC00000BB`. On the target thread, the summary retained only the allowlisted
runtime names `msvcrt.dll` and `ucrtbase.dll`; the CRT-only missing-module
list was empty. No D3D11 or DXGI load was seen. This was one run, so it is
not a repeated-run stability result, and absence from the allowlist does not
describe other module categories.

The independent `windows-ucrt-runtime-probe.exe` imports `malloc`, `memcpy`,
`strlen` and `free` from UCRT, checks the results, then exits with Windows
status `0x00005C21`. It passed under the same Wine 11.23 install using a
copy-on-write initialized prefix. The test binary uses a custom PE entry
point: it checks ordinary UCRT export resolution and calls, not the normal
MSVC CRT startup sequence. A separate standard-entry PE links Wine 11.23's
`dlls/ucrtbase/x86_64-windows/crt_main.o` and matching UCRT import archive.
Its `.CRT$XCU` initializer sets a marker, and `main` checks that marker plus
the initialized `argc`/`argv` before returning `0x41`. `make
ucrt-crt-startup-test` passed with a fresh temporary prefix. This verifies
the narrow Wine UCRT CRT startup path; it does not establish that the Player
uses the same startup object or identify a defect. Static import metadata
found no direct UCRT, MSVCRT, VCRuntime or CRT API-set imports in
`RobloxPlayerBeta.exe` or `RobloxPlayerBeta.dll`; transitive imports and
dynamic loads are outside that result. The DLL file in the FLS trace prefix
matched the previously installed DLL and directly imports ordinary FLS,
heap, loader and memory APIs from `KERNEL32.dll`. Import presence does not
prove a call during attach.

### Targeted loader controls

The ordinary `windows-getmodulehandleex-probe.exe` control verified the
documented [`GetModuleHandleExW`](https://learn.microsoft.com/en-us/windows/win32/api/libloaderapi/nf-libloaderapi-getmodulehandleexw) behavior for named
lookup with reference-count increment, `UNCHANGED_REFCOUNT`, a null module
name for the process executable, `FROM_ADDRESS`, the null output on failure,
and the missing-module last-error `0x7e` (`ERROR_MOD_NOT_FOUND`). It returned
its success sentinel
under Wine 11.23. The matching Player ran once in a fresh copy-on-write
prefix with only `GetModuleHandleExW` and `GetLastError` selected. The exit
remained `0xC00000BB`, but no `GetModuleHandleExW` call appeared in the
sanitized output. A matching ordinary PE produced five captured calls through
the same profile, verifying the filter path. The Player trace also had two
unassociated `GetLastError` Relay records, which were omitted; filtered Relay
absence still does not prove no call through an unobserved route.

The direct-import [`LoadLibraryExW`](https://learn.microsoft.com/en-us/windows/win32/api/libloaderapi/nf-libloaderapi-loadlibraryexw) control verified a normal load, a
`LOAD_LIBRARY_SEARCH_SYSTEM32` load (`0x00000800`), and a missing-module
failure with `GetLastError()==0x7e` (`ERROR_MOD_NOT_FOUND`). Under the same Wine 11.23 build, a fresh
Player prefix trace recorded three `LoadLibraryExW` calls before the WinSta
callback. Each had `flags=0x00000800`, a non-null opaque module argument, a
null file handle, and a non-null return. No failed call or paired error was
observed. The Player still exited with `0xC00000BB`; no graphics or interface
appeared. Module names and pointer values were omitted, so the trace does not
identify which DLLs were loaded. These successful calls do not establish the
cause of termination, and no Wine fix was justified.

The complete
`make startup-probe-test` target passed under the packaged Wine 11.23 build,
including this PE and the existing independent startup probes.

### `FlsGetValue2` export patch

The Player's earlier loader trace showed Wine 11.23 could not resolve
`FlsGetValue2` from `kernelbase.dll`. A local patch against Wine commit
`6a4bd25bb98dd0a840bef4a5ee8e8f4e07f3a987` adds the function using the
existing `RtlFlsGetValue` path, exports it from `kernelbase`, forwards it
from `kernel32`, and declares it in `fibersapi.h`. Its intended distinction
from `FlsGetValue` is preserving `LastError`; the public sources and the
limits of that contract are in [the patch notes](docs/wine-integration-patch.md).

`windows-fls-value2-probe.exe` looks up the function in both modules, checks
empty and populated FLS slots, and verifies a sentinel `LastError` remains
unchanged. Unmodified Wine 11.23 fails at the missing export (Unix low byte
`0x21`); the locally rebuilt modules pass with the expected `0x41` sentinel.
The unchanged Player was run once with the patched Wine build. The sanitized
trace no longer recorded the missing-export warning, while the process exit
remained `0xC00000BB`. This does not confirm that the Player called the
export. No D3D11/DXGI load or interface appeared. The absent export is a
concrete compatibility gap, but this run does not establish its relation to
the Player's startup failure.

### Narrow call-site trace and DLL attach control

A later trace selected only `kernelbase.FlsGetValue2`. It preserved the
baseline Player status `0xC00000BB` and recorded one call/return with a null
result during the outer attach before the WinSta callback. It recorded no
allowlisted call inside or after WinSta. The Player's attach still did not
return and no graphics module loaded. The trace establishes the call and its
safe result class for that run, not why the caller checks the value.

`windows-fls-value2-attach-probe.exe` loads an ordinary test DLL whose
`DLL_PROCESS_ATTACH` callback resolves and calls the patched function. It
checks null for an empty FLS slot, a marker after setting the slot, and
`LastError` preservation for both reads. `make fls-value2-test` passed both
the direct PE and the DLL-attach PE in one fresh temporary prefix. This
reproduces the loader context and API behavior without demonstrating a
Player-specific failure. The `FlsGetValue2` lead is closed unless new
evidence connects it to termination.

The Player and the startup probe both loaded the shared core modules. The
Player also caused Wine to log a lookup for `FlsGetValue2` in
`kernelbase.dll` that returned “not found”. The independent FLS executable
reproduces that export lookup result under the same Wine build and prefix.

No Wine `err:` records appeared in the Player trace. No D3D11 or DXGI module
load, bridge call or Player startup log was observed. The executable's main
entry point was not observed; `RobloxPlayerBeta.dll` process attach remained
in progress through the explicit process termination. The missing FLS
lookup, synthetic module query result and hard-error stub have no established
causal link to that decision.

## What this establishes

- Wine 11.23 executes an ordinary x64 PE and a basic `GetModuleHandleW`
  call in the same environment where the Player exits.
- The Player and both probes load the same `ntdll.dll`, `kernelbase.dll`
  and `kernel32.dll` core modules.
- The `FlsGetValue2` lookup is absent from Wine 11.23's `kernelbase.dll`,
  both in the Player trace and in an independent executable.
- The standard FLS allocation, set, get and free operations pass after the
  missing-export lookup in the independent test.
- An ordinary test DLL completes `DLL_PROCESS_ATTACH` after the missing
  lookup and its containing PE returns the expected sentinel low byte.
- In a relay trace, the Player's `GetProcAddress` returns `NULL` and later
  memory-protection calls are observed. That instrumentation changes the
  Player exit status, so the trace is not used as baseline behavior.
- With `RelayInclude`, the Player exit matches the light-trace baseline and
  several post-lookup APIs return success. This remains instrumented evidence.
- A Wine-only PE test confirms the Wine 11.23 `NtRaiseHardError` stub returns
  `STATUS_NOT_IMPLEMENTED`, while the Player's process exit is
  `STATUS_NOT_SUPPORTED`.
- The syscall-channel trace shows a successful `SystemModuleInformationEx`
  query, then the hard-error stub return, then an explicit Player call to
  `NtTerminateProcess` with `STATUS_NOT_SUPPORTED`.
- Ordinary PE probes confirm the class `0x4d` query returns success and the
  `NtTerminateProcess` child status reaches the process status helper. They do
  not inspect the query data or reproduce the Player's decision.
- The Player's lookup occurs during `RobloxPlayerBeta.dll` process attach;
  the log contains no return from that attach routine before process exit.
- The same exit status remains specific to the Player in these tests.
- Neither bridge nor graphics initialization is observed in the Player run.

## What remains unknown

It is unknown why the Player chooses `STATUS_NOT_SUPPORTED`. The successful
class `0x4d` query returns synthetic data under Wine 11.23, but our trace does
not capture its contents. It is also unknown whether the Player reacts to
that data, the `NtRaiseHardError` stub return, or another earlier condition.
No independently reproducible ordinary API failure has been tied to the
decision. The executable main entry point and graphics initialization were
not observed, and no login or gameplay was verified.

## Compatibility decision

No change to the Wine module-information result or Roblox-facing shim is
proposed. The Player uses a kernel-module information query in the observed
attach path, and changing its payload to affect the Player's decision could
interfere with its security mechanisms. The missing `FlsGetValue2` export is
still an independent Wine compatibility difference, but no evidence links it
to this explicit termination. Any unrelated Wine compatibility change needs
its own ordinary PE reproduction.

## Reproduction

Build the PE probes and process status helper. Wine development headers and
import libraries are needed for the helper. On Arch, pass the Wine package
paths when they differ from the Makefile defaults.

```sh
make startup-probes
python3 tools/compare_player_probe.py \
  --wine /path/to/wine \
  --prefix /path/to/clean-prefix \
  --player /path/to/RobloxPlayerBeta.exe \
  --output /tmp/roblox-startup-comparison
```

The prefix must already be initialized and must not have DXVK or the bridge
configured. The command runs all three targets sequentially in the same
prefix and writes a path-free JSON comparison plus redacted local traces.
For the probe-only test in an automatically created temporary prefix:

```sh
make startup-probe-test
```

The probe-only test verifies ordinary entry-point execution, checks the
`FlsGetValue2` lookup result, calls it if present, records whether last-error
state changed, verifies ordinary FLS operations, and checks that a separate
ordinary DLL can complete process attach after looking up the export. On
Wine 11.23 the export is absent, so its call and last-error behavior remain
unobserved. It also checks `NtRaiseHardError`'s Wine return and full
`NtTerminateProcess` status propagation through the process helper. The
default probe suite no longer issues the system-module information query;
its prior status-only observation remains historical evidence and its
returned data is outside this investigation.

To reproduce the syscall-channel comparison on a copied prefix, run:

```sh
cp -a --reflink=auto /path/to/clean-prefix /tmp/roblox-syscall-prefix
python3 tools/compare_player_probe.py \
  --wine /path/to/wine \
  --prefix /tmp/roblox-syscall-prefix \
  --player /path/to/RobloxPlayerBeta.exe-in-the-copy \
  --wine-debug '+syscall,+module,+loaddll,+seh,+process' \
  --output /tmp/roblox-syscall-comparison
```

Compare it with the lighter default trace; the syscall-channel run also adds
instrumentation and should not be treated as a timing benchmark. The trace
helper clears bridge and DXVK-related environment settings and redacts paths
in its local log.

To reproduce a filtered relay trace, copy the clean prefix first, then set
`RelayInclude` only in that copy. The following filter was used for this
comparison:

```sh
cp -a --reflink=auto /path/to/clean-prefix /tmp/roblox-relay-prefix
WINEPREFIX=/tmp/roblox-relay-prefix wine reg add 'HKCU\Software\Wine\Debug' \
  /v RelayInclude /t REG_SZ \
  /d 'kernel32.GetProcAddress;kernelbase.GetProcAddress;kernel32.VirtualProtect;kernelbase.VirtualProtect;ntdll.NtProtectVirtualMemory;kernel32.FlsAlloc;kernel32.FlsSetValue;kernel32.FlsGetValue;kernel32.FlsFree;ntdll.NtRaiseHardError;ntdll.NtTerminateProcess;ntdll.RtlExitUserProcess;kernel32.TerminateProcess;kernel32.ExitProcess' /f
python3 tools/player_trace.py \
  --wine /path/to/wine \
  --prefix /tmp/roblox-relay-prefix \
  --target /path/to/RobloxPlayerBeta.exe-in-the-copy \
  --helper build/process-status.exe \
  --wine-debug '+relay,+module,+loaddll,+seh,+process' \
  --output /tmp/roblox-filtered-relay
```

Compare this result with the same prefix without `+relay`; even filtered
relay tracing adds instrumentation.

For the current ordinary-API allowlists, use a separate clean prefix clone
for each profile. The profile generator prints only the selected export
names; the trace helper writes local redacted logs, and the reducer writes a
pointer-free summary:

```sh
profile=registry-metadata
prefix_copy="/tmp/roblox-${profile}-prefix"
trace_output="/tmp/roblox-${profile}-trace"
cp -a --reflink=always /path/to/clean-prefix "$prefix_copy"
relay_include=$(python3 tools/compare_attach_gap.py --show-relay-include "$profile")
WINEPREFIX="$prefix_copy" /path/to/wine reg add 'HKCU\Software\Wine\Debug' \
  /v RelayInclude /t REG_SZ /d "$relay_include" /f
python3 tools/player_trace.py \
  --wine /path/to/wine \
  --prefix "$prefix_copy" \
  --target /path/to/RobloxPlayerBeta.exe \
  --helper build/process-status.exe \
  --relay-profile "$profile" \
  --wine-debug '+relay,+module' \
  --expected-exit-code 0xc00000bb \
  --output "$trace_output"
python3 tools/compare_attach_gap.py \
  --baseline-summary /path/to/light-player-summary.json \
  --profile "$profile" \
  --trace "$profile" "$trace_output/summary.json" \
  "$trace_output/wine-loader-seh.log"
```

Run each desired profile in a fresh copy-on-write prefix clone. The comparison
exits successfully as a report even when an
instrumented Player run changes status, so check `baseline_status_preserved`
before using its call sequence as baseline evidence. Only the API names and
safe result classes are retained in the reducer output.
