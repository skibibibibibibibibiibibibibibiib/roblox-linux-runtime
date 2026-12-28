# Player startup comparison

## Same-prefix results

Wine 11.23 ran the unchanged Player and two ordinary x64 PE probes in the
same fresh Wine prefix, using the same process status helper and
`+module,+loaddll,+seh,+process` diagnostics.

| Target | Process / image | Entry point | Windows exit code | Relevant observation |
|---|---|---|---|---|
| Official Player | Created / loaded | Not established | `0xC00000BB` | No D3D11 or DXGI load; one missing `FlsGetValue2` lookup |
| Minimal startup probe | Created / loaded | Confirmed by its sentinel exit | `0x000051A7` | `GetModuleHandleW(NULL)` succeeded |
| FLS probe | Created / loaded | Confirmed by its encoded result | `0x000051A7` | `FlsGetValue2` lookup absent; ordinary FLS operations passed |

All three traces show `ntdll.dll`, `kernelbase.dll` and `kernel32.dll`
loading in the target thread. Neither probe loaded D3D11 or DXGI. The status
helper returned its own success status after retrieving each target's full
Windows exit code.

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
- The same exit status remains specific to the Player in these tests.
- Neither bridge nor graphics initialization is observed in the Player run.

## What remains unknown

It is unknown whether the Player requires `FlsGetValue2`, falls back to
other FLS functions, or treats its absence as optional. Its missing lookup
does not by itself explain `STATUS_NOT_SUPPORTED`. The hard-error stub
notice also has no established causal link. No Player entry-point execution
or graphics initialization was observed, and no login or gameplay was
verified.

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
state changed, and verifies ordinary FLS operations. On Wine 11.23 the export
is absent, so its call and last-error behavior remain unobserved.
