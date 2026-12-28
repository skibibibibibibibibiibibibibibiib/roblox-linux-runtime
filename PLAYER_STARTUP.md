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

A relay trace showed the Player's `GetProcAddress` returning null, followed
by memory-protection calls. Under this heavier tracing the Player exited
with `0x00000001`; a lighter trace of the same prefix returned
`0xC00000BB`. The relay result is not treated as baseline behavior. The
different trace results still do not identify a cause or make the
`NtRaiseHardError` notice causal.

The Player image and the shared `ntdll.dll`, `kernelbase.dll` and
`kernel32.dll` modules load. There are no Wine `err:` records and no
D3D11 or DXGI module load in the trace. Wine also logs an
`NtRaiseHardError` stub notice near exit. Its relation to the status is
unknown. The Player's entry-point execution is not established.

The comparison rules out a blanket inability to start ordinary x64 PEs in
this Wine prefix. It does not identify a Player-specific cause. No login or
gameplay was verified.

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

The next task is to observe more of the Player DLL attach path with targeted
diagnostics while separating instrumentation effects from baseline behavior.
The existing ordinary PE tests cover the missing lookup and successful
standard FLS operations but cannot determine the Player's use of the null
result. If a concrete behavior gap is confirmed, the narrow candidate belongs
in Wine's `kernelbase.dll` implementation and should have a focused ordinary
PE test. No shim has been added to this project.
