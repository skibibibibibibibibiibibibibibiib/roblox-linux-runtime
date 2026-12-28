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

## Player trace details

The Player and the startup probe both loaded the shared core modules. The
Player also caused Wine to log a lookup for `FlsGetValue2` in
`kernelbase.dll` that returned “not found”. The independent FLS executable
reproduces that export lookup result under the same Wine build and prefix.

No Wine `err:` records appeared in the Player trace. No D3D11 or DXGI module
load, bridge call or Player startup log was observed. Wine logged an
`NtRaiseHardError` stub notice near exit. The test does not establish that
either the missing FLS export or the hard-error notice caused the Player's
exit status. Image loading does not prove that the Player reached its entry
point.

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
- The Player's lookup occurs during `RobloxPlayerBeta.dll` process attach;
  the log contains no return from that attach routine before process exit.
- The same exit status remains specific to the Player in these tests.
- Neither bridge nor graphics initialization is observed in the Player run.

## What remains unknown

It is unknown whether the Player requires `FlsGetValue2`, falls back to
other FLS functions, or treats its absence as optional. The ordinary DLL
probe shows that the lookup alone need not prevent process attach. The
Player's relay trace shows it continues into later calls after the null
result, but relay instrumentation changes its exit status and does not show
the full remaining attach path. This still does not explain
`STATUS_NOT_SUPPORTED`. The hard-error stub notice has no established causal
link. No Player entry-point execution or graphics initialization was
observed, and no login or gameplay was verified.

## Narrow compatibility proposal

The Windows SDK exposes the declaration for Windows 10 targets. A narrowly
scoped upstream Wine candidate is to provide the corresponding
`kernelbase.dll` export with behavior verified against supported Windows
versions, plus focused tests for lookup, return value and last-error behavior.
Wine owns that DLL. No project bridge shim has been added. The missing export
alone is not evidence that this change would make the Player start.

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
unobserved. To capture the Player's dynamic lookup and subsequent API calls,
the trace helper accepts `--wine-debug '+relay,+module,+loaddll,+seh'`;
compare that run with a lighter trace because relay logging changed the
observed exit status in this environment.
