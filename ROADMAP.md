# Roadmap

This is a working plan. Update it when tests establish new results.

## Verified

- Native timing, Unicode and selected Win64 event operations.
- Windows x64 test clients calling the Linux bridge under Wine.
- V2 concurrent requests, disconnect cleanup and system time dispatch.
- D3D11 test presentation and input under Wine and DXVK, including the
  RTX 5070 KDE Wayland hardware run.
- A tested, pointer-free Wine syscall summary tool for the observed Player
  startup trace.
- A tested attach-gap reducer that pairs direct Wine loader callback returns
  and confirms the nested `winsta.dll` callback returned success while the
  outer Player attach did not return. It parses both Wine relay call formats,
  classifies loader/SEH/stub records, and summarizes memory/runtime and
  filesystem-metadata allowlists without retaining arguments or pointers.

## Next

1. Track the work in [issue #1](https://github.com/skibibibibibibibibiibibibibibiib/roblox-linux-runtime/issues/1).
   Preserve the baseline Player status while identifying ordinary user-mode
   calls inside the still-active `RobloxPlayerBeta.dll` attach after the
   successful nested WinSta callback. The `memory`, `runtime` and
   `filesystem-metadata` allowlist runs preserved `0xC00000BB`. The selected
   file APIs did not appear in the attach interval. The only post-WinSta
   allowlisted API remains `HeapFree`, returning `TRUE`, with caller unknown.
   Next, trace only registry key open/close APIs and do not read value data.
   Keep environment, process-identity, module-load and network APIs outside
   scope until evidence justifies them; do not inspect security or
   system-module information.
2. For any concrete candidate failure, build a standalone Windows PE under
   Wine 11.23 and compare its behavior with reliable Windows documentation or
   an independent Windows test. The observed `HeapFree` result is `TRUE`; no
   other new compatibility discrepancy was established. The missing
   `FlsGetValue2` lookup and Wine's `NtRaiseHardError` stub remain separately
   observed but unlinked to the Player's decision. The default probe suite
   does not issue a system-module information query.
3. If a concrete, relevant API difference is established, implement only a
   narrow Wine-compatible fix with an ordinary PE regression test. Retest the
   unchanged Player only when evidence supports the change.

The architecture and licensing review of TuxBlox, Quadra and Rosemary is
recorded in [upstream project review](docs/upstream-project-review.md). No
third-party source was copied; Wine remains the Win32 backend.

## Later, when justified

- Extend bridge lifecycle and transport only as required by real clients.
- Add focused ordinary Windows tests for file, process and memory behavior
  as concrete compatibility needs emerge.
- Expand graphics coverage to textures, shaders and device recreation.
- Evaluate remaining desktop integration and audio after startup work.

No Player login or gameplay has been verified.
