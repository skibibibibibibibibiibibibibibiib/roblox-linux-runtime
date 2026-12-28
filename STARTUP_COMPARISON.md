# Player startup comparison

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
callback return result when Wine logs it, a count of later target-thread records, and
the presence of four allowlisted ordinary relay exports. It never prints
Wine arguments, pointers, raw records or paths. Its synthetic regression
test checks nested attach pairing, thread selection, status parity and
pointer omission; `make test` runs it.

The reducer confirms that Wine 11.23's syscall-channel trace contains a
`winsta.dll` `MODULE_InitDLL` return value of `1` on the Player thread. The
filtered relay traces show only `process_attach` wrapper start/end markers,
so their `END` marker alone is not evidence of the callback return value.
In all three saved diagnostic summaries, the Player status remains
`0xC00000BB`. The `RobloxPlayerBeta.dll` `MODULE_InitDLL` call has no paired
return, and its `process_attach` wrapper has no end marker before exit.

After the `winsta.dll` wrapper ends, neither filtered relay trace contains a
call/return record for the four selected exports (`GetProcAddress`,
`VirtualProtect`, `FlsAlloc` and `LCMapStringEx`). That is a limit of the
allowlist, not proof that no other user-mode API ran. The reducer counts six
and five later target-thread records in the two filtered relay logs and ten
in the syscall-channel log; those counts describe channel output, not API
call totals. The syscall-channel trace records the already documented final
native-call sequence, but still does not reveal the Player's reason for
terminating. No system-module query data was read or changed during this
comparison.

The smallest remaining observation gap is therefore the ordinary user-mode
work inside the still-active Player DLL attach after the nested WinSta
callback. Expanding full relay tracing previously changed the observed exit
status, so broader relay logs cannot be treated as baseline behavior. The
current evidence does not establish a new API failure.

The independent ordinary FLS probes still establish only that Wine 11.23
does not resolve `FlsGetValue2`, while ordinary FLS operations and a separate
DLL attach succeed. The hard-error probe independently reproduces Wine's
`STATUS_NOT_IMPLEMENTED` result. No reliable Windows runtime contract or
causal connection to the Player's exit was established for either
observation. No Wine fix is justified.

## Player trace details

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
