# Player startup record

## Observed result

Wine 11.23 returns **0xC00000BB (STATUS_NOT_SUPPORTED)** for the unchanged
official x64 Player in a Wine + DXVK + bridge setup and in a fresh Wine-only
prefix. The tested Player executables had identical SHA-256 hashes. Wine
creates the process and the status helper retrieves the full exit code.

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

The post-WinSta allowlist currently covers module resolution, memory
protection, FLS, heap/virtual memory, locale/text and synchronization. It
does not cover file, registry, environment, process-identity, module-load or
network APIs, and it cannot observe direct user-mode code that does not cross
one of the selected exports. Security-related APIs and system-module data
remain excluded. The trace therefore narrows the ordinary API sequence but
does not establish that the remaining attach has no other activity. No
independent API failure or relevant Wine compatibility defect was exposed,
so no fix was added.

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

The next task is to narrow the remaining ordinary user-mode activity without
expanding into security-sensitive diagnostics. Any concrete candidate must
be reproduced by an ordinary Windows PE and compared with reliable Windows
behavior before a Wine fix is considered. The observed module-information
payload is outside this investigation and will not be changed. No shim has
been added to this project.
