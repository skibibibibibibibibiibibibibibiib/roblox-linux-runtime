# Compatibility matrix

The v2 bridge is an opt-in test interface imported from compatwin.dll. It
does not replace Wine's kernel32 or automatically intercept application calls.

| Area | API or feature | Status | Windows integration evidence |
|---|---|---|---|
| Synchronization | CreateEventW | Partial | Manual/auto reset, unnamed events |
| Synchronization | SetEvent, ResetEvent | Partial | Cross-thread signal and reset |
| Synchronization | WaitForSingleObject | Partial | Immediate and finite timeouts, cross-thread signal, interrupted infinite wait |
| Synchronization | CloseHandle | Partial | Close and invalid-handle error |
| Errors | GetLastError, SetLastError | Wine | Forwarded to kernel32, error observed by PE test |
| System time | GetSystemTimeAsFileTime | Partial | Linux clock, interval and benchmark tested |
| Threads | CreateThread, WaitForMultipleObjects | Wine | Used by PE tests for coordination |
| Files and directories | Win32 file APIs | Wine | No project-specific integration test yet |
| Registry metadata | RegOpenKeyW/ExW, RegCreateKeyW/ExW, RegQueryInfoKeyW, RegCloseKey | Wine | Ordinary PE tests existing-key open/create, metadata query and close; missing-key status `0x2` matches documented behavior; values are not read |
| Processes | Process creation | Wine | No project-specific integration test yet |
| Environment | Environment APIs | Wine | Used internally to configure bridge |
| C runtime loading | `msvcrt.dll`, `ucrtbase.dll` | Wine | One sanitized Player run loaded both on the target thread and showed no missing DLL in the CRT allowlist; full startup-probe suite passed, including an x64 PE resolving UCRT `malloc`, `memcpy`, `strlen`, and `free` |
| C runtime startup | Wine UCRT `mainCRTStartup` | Verified for a narrow PE control | An ordinary x64 PE linked Wine 11.23's CRT startup object and UCRT import library, ran a `.CRT$XCU` initializer, validated `argc`/`argv`, and returned its sentinel under a fresh temporary prefix; this does not establish the Player's own CRT path |
| Player DLL static imports | FLS, heap, loader, memory APIs | Observed, behavior partly tested | The trace-matching DLL imports these ordinary `KERNEL32` APIs; one `GetModuleHandleExW` profile recorded no calls, while `LoadLibraryExW` produced three successful system32-search calls before WinSta; names were omitted, and import metadata alone does not establish call behavior |
| DLL process attach | PE DLL initialization | Wine | Direct same-thread `MODULE_InitDLL` trace pairs `winsta.dll` return `1`; outer Player attach has no return |
| Thread/FLS | `FlsGetValue2` | Local Wine 11.23 patch | Filtered Player trace saw one null-returning call before WinSta attach and retained `0xC00000BB`; ordinary PE direct and `DLL_PROCESS_ATTACH` tests pass empty/populated slot and `LastError` checks; no causal link established |
| Native hard error | NtRaiseHardError | Stub in Wine 11.23 | Ordinary Wine-only PE returns `STATUS_NOT_IMPLEMENTED`; no reliable Windows runtime comparison or causal link established |
| System information | NtQuerySystemInformation class 0x4d | Historical status-only observation | Earlier trace recorded `STATUS_SUCCESS`; returned data was not read and is outside the active probe suite |
| Process termination | NtTerminateProcess | Wine | Player explicitly supplies `STATUS_NOT_SUPPORTED`; ordinary child reproduces full status propagation |
| Diagnostics | Wine syscall summary | Implemented | Tested parser selects class `0x4d` thread and omits syscall pointer arguments |
| Diagnostics | Attach-gap reduction | Implemented | Parses both Wine relay Call/Ret formats, classifies loader/SEH/stub records, applies a second per-profile allowlist before writing, and emits sanitized result classes; memory, runtime, filesystem and registry metadata profiles preserve Player status |
| Diagnostics | Execution sampling | Not used | `perf` is absent; general samples may contain instruction pointers/callchains, while aggregate counters cannot identify Windows API boundaries; no sampled Player status was measured |
| Diagnostics | Wine release/source comparison | Completed | Vanilla upstream 11.22 and 11.23 builds; identical ordinary PE sentinel; unchanged Player returned `0xC00000BB` in 3/3 runs on each; focused loader/runtime source review found no credible cause |
| Memory | VirtualAlloc, VirtualFree, VirtualProtect, VirtualQuery | Wine | Ordinary x64 PE exercised reserve/commit/protect/decommit/recommit/query and returned `0x52A1` under Wine 11.22 and 11.23; no version difference reproduced |
| Process startup signaling | CreateProcessW, CreateEventW, OpenEventW, SetEvent, WaitForSingleObject | Wine | Ordinary x64 parent/child PE completed a named-event startup handshake and verified child exit under Wine 11.23; installer protocol remains unknown |
| Roblox installer startup | Installer client startup hand-off | Fails | Two existing Wine 11.23 installer logs say `InstallerFailedToLaunchClient` after about 99 seconds; no API or signal mechanism identified |
| Roblox platform support | Linux PC Player | Unsupported by Roblox | Roblox's published PC requirements list 64-bit Windows 10/11 and state Linux is unsupported; this does not explain the Wine exit or prove technical impossibility |
| Graphics, audio, input | Wine facilities | Delegated | No project-specific tests yet |
| Roblox Player | Startup | Refused by the Player | The Player requests a "Wine is not supported." message box, then exits (3/3 runs); Three fresh-prefix runs each under upstream Wine 11.22 and 11.23 source builds returned `0xC00000BB`; a local `FlsGetValue2` export patch resolves the prior lookup but leaves the exit unchanged; no Player attach return or graphics load is established |
| Roblox Player | Login and gameplay | Untested | No successful Player startup |

Partial means only the tested subset is implemented. Named events and custom
event attributes are rejected. The bridge only accepts its own event handles.
Finite waits above 60 seconds are rejected. Wine's ordinary APIs remain
available to applications.

## Measurements

The Windows test times 100 sequential bridged FILETIME requests using
QueryPerformanceCounter. One instrumented run measured 21.0 ms for a single
client and 27.2–27.9 ms per client with three concurrent clients. These are
end-to-end times including connection setup, Wine and server logging. They are
not GPU or gameplay benchmarks. Rerun `make integration-v2` for current numbers.

The native synchronization test separately measured approximately 3.15 ms
for 100,000 zero-time waits. That excludes the Windows bridge and is not
comparable to the FILETIME measurement.

## Graphics and windowing

| Feature | Status | Evidence |
|---|---|---|
| Win32 window creation and closing | Verified | Windows GUI test under Wine/X11 |
| Resize and swap-chain recreation | Verified | D3D11 ResizeBuffers and pixel readback |
| Focus, keyboard and mouse | Verified | Windows messages after SendInput on Xvfb |
| D3D11/DXGI presentation | Verified | DXVK 3.2.1 logs and successful Present |
| Vulkan rendering | Verified on software | Mesa lavapipe |
| Linux bridge coexistence | Verified | GUI event calls recorded by v2 server |
| Native Wayland / NVIDIA | Verified on RTX 5070 | See hardware validation below |
| Roblox graphics and gameplay | Unverified | Player startup exited before observed graphics initialization |

See [GUI.md](GUI.md) for reproduction and measurement scope.

## Native hardware validation

| Feature | Status | Evidence |
|---|---|---|
| RTX 5070 Vulkan device | Verified | DXVK created NVIDIA device and skipped llvmpipe |
| KDE native Wayland | Verified | Wine Wayland driver loaded with DISPLAY unset |
| Borderless fullscreen and restore | Verified | Swap-chain sizes 632x446, 3840x2160, 632x446 |
| Multiple windows | Verified | Second swap chain presented 18,481 frames |
| Focus and input | Verified at Win32 message level | Focus transitions, key and mouse events; some may be synthetic |
| Stability | Verified for 120 seconds | Exit 0, no graphics failure |
| GPU timing / HDR | Partial | Timing and display metadata warnings remain |
| Audio and full Player integration | Unverified | No successful Player startup or audio test |

See [GUI.md](GUI.md) for reproduction and measurements.

## Player startup

The official installer placed the Player on disk. Two direct launches exited
with `0xC00000BB` (`STATUS_NOT_SUPPORTED`). No DXVK initialization log
appeared. The bridge was running during the final attempt and recorded no
Player calls. A clean Wine comparison returned the same status. The exact
cause remains unknown. See [STARTUP_COMPARISON.md](STARTUP_COMPARISON.md).
No login or gameplay has been verified.
