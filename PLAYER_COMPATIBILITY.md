# Player compatibility scope

Roblox's [published requirements](https://en.help.roblox.com/hc/en-us/articles/203312800-Computer-Hardware-Operating-System-Requirements)
list 64-bit Windows 10 or 11 and DirectX 10 or higher feature-level support
for the Windows app. Roblox does not list Linux as supported. The official
[installation guide](https://en.help.roblox.com/hc/en-us/articles/204473560-How-to-Install-and-Play-Roblox)
describes launching an experience from a browser.

The Player itself says why it exits under Wine: it requests a message box
reading "Wine is not supported." This is recorded in
[STARTUP_COMPARISON.md](STARTUP_COMPARISON.md#the-players-exit-message) and
supersedes statements below that the reason is unknown.

The hardware test verifies one D3D11 presentation path through Wine and
DXVK on the RTX 5070. The tested Player build exits with
`STATUS_NOT_SUPPORTED` before any D3D11 or DXGI module load was observed.
The syscall trace shows the Player queries `SystemModuleInformationEx`
successfully, calls the Wine `NtRaiseHardError` stub (which returns
`STATUS_NOT_IMPLEMENTED`), then calls `NtTerminateProcess` with
`STATUS_NOT_SUPPORTED`. Wine 11.23 returns synthetic data for the module
query. The reason for the Player's decision remains unknown; no module data
was inspected or changed.

No bounded execution sample was taken. The available general profiling route
would either expose instruction addresses/stacks or produce aggregate counters
without Windows API boundaries. A status-only Wine release comparison is
complete: the same Player hash returned
`0xC00000BB` in three fresh-prefix runs under upstream Wine 11.22 and three
under 11.23. The ordinary x64 control reached its expected entry-point
sentinel on both. This does not support a regression specific to 11.23, and
the status-only comparison did not observe a graphics or interface milestone.
Further Wine version runs are paused until a concrete hypothesis exists. The
focused Wine 11.22-to-11.23 source review found no credible cause tied to the
observed startup behavior. A small ordinary x64 memory-management PE passed
the documented reserve/commit/protect/decommit/recommit/query sequence on
both builds; the Player trace does not establish that sequence. No Wine fix
was justified and Roblox was not rerun. The version-difference route is
closed. The next evidence gate was to check for an existing coarse
application-provided startup diagnostic, without collecting protected data
or adding more API tracing. See
[the source review](STARTUP_COMPARISON.md#focused-wine-1122-to-1123-source-review).

That diagnostic check found two existing installer logs reporting
`InstallerFailedToLaunchClient`: the client did not signal startup after
roughly 99 seconds. They do not identify the signal mechanism or a failing
Windows API. A new ordinary parent/child PE verifies `CreateProcessW` plus a
named-event startup handshake under Wine 11.23, but there is no evidence this
is the installer's protocol. The test passes and no compatibility defect was
reproduced. Further Player probing is paused until a specific ordinary API
expectation becomes observable. See
[the installer diagnostic and PE control](STARTUP_COMPARISON.md#existing-installer-startup-diagnostic).

Two additional allowlisted relay traces in copy-on-write prefixes retained
the same `STATUS_NOT_SUPPORTED` exit. They captured memory, FLS, locale/text
and synchronization export names without retaining call arguments. Only one
allowlisted export appears after the WinSta wrapper: `HeapFree`, returning
`TRUE`. Its caller is not identifiable from these traces. A separate
filesystem-metadata profile selected file open, attribute, enumeration and
handle-metadata APIs, but none appeared in the attach interval. File
read/write APIs, environment, process-identity, module-load and network
categories remain unobserved. Two fresh-prefix registry-metadata runs each
observed two `RegOpenKeyExW` calls and one `RegCloseKey` before the WinSta
callback, with statuses success, `0x2`, and success. No selected registry API
appeared inside or after the callback. An ordinary PE under Wine 11.23
reproduced the documented missing-key status and passed open/create,
metadata-query and close operations; no compatibility defect was found.
Registry values, key paths, access-control data and security-related
diagnostics remain excluded.

## Remaining integration work

| Area | Current evidence | Next ordinary test |
|---|---|---|
| Graphics | D3D11 clear, readback, presentation, resize and input tested | Shader and texture rendering, device recreation |
| Windowing | Native Wayland windows and borderless round trip tested | Relative mouse motion, multi-monitor and DPI changes |
| Audio | Not tested | WASAPI playback and device changes |
| Browser handoff | Launcher accepts Roblox URI arguments | KDE desktop URI dispatch in a disposable test profile |
| Windows runtime | Selected synchronization and time calls tested | File, process and memory operations through Wine |
| Network and web | Not tested with Player | Ordinary HTTPS and WebView application tests |
| Player | Startup failed | Installer placed the Player on disk; direct launches returned STATUS_NOT_SUPPORTED |

These are candidate tests for a Windows desktop runtime. The public
requirements do not establish that the Player uses every listed API.
Wine supplies the general Windows APIs; the project bridge remains opt-in.
Any compatibility restriction must be respected. The project includes no
Player binary changes or protection overrides.

The Player startup result is described in
[STARTUP_COMPARISON.md](STARTUP_COMPARISON.md). A missing export lookup is
reproduced, but it is not linked to the exit. The Player explicitly passes
the observed exit status to `NtTerminateProcess`; no ordinary API failure
explaining that decision has been established. No gameplay has been
verified.

The same-prefix startup comparison establishes that a minimal Windows x64
executable reaches its entry point under Wine 11.23. It also reproduces a
missing `FlsGetValue2` lookup while ordinary FLS operations pass. The Player
lookup occurs during `RobloxPlayerBeta.dll` process attach. An ordinary test
DLL completes its own process attach after the same missing lookup, so the
lookup alone is not unconditionally fatal to Wine's loader. Filtered relay
traces show memory protection, FLS allocation, critical-section setup,
locale/text conversion and one post-WinSta `HeapFree` returning `TRUE`.
`winsta.dll` attach also returns success in the syscall-channel trace. The
Player's own attach callback does not return. Wine's `NtRaiseHardError` stub
returns `STATUS_NOT_IMPLEMENTED` in an ordinary PE probe; its relation to the
Player exit remains unknown. See
[STARTUP_COMPARISON.md](STARTUP_COMPARISON.md).
