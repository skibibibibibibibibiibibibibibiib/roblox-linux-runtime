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

## Next

1. Track the work in [issue #1](https://github.com/skibibibibibibibibiibibibibibiib/roblox-linux-runtime/issues/1).
   A same-prefix ordinary DLL probe now confirms that a missing
   `FlsGetValue2` lookup can complete successfully during `DLL_PROCESS_ATTACH`
   on Wine 11.23. The Player lookup occurs during
   `RobloxPlayerBeta.dll` process attach, but its use of the null result is
   unknown.
2. Continue investigating the incomplete Player DLL attach path. A syscall
   trace shows a successful `SystemModuleInformationEx` query, Wine's
   `NtRaiseHardError` stub returning `STATUS_NOT_IMPLEMENTED`, then an
   explicit Player `NtTerminateProcess(..., STATUS_NOT_SUPPORTED)` call.
   Wine 11.23 supplies synthetic module information; its payload was not
   inspected. Do not alter that security-sensitive result to affect the
   Player. Look for an independently reproducible, non-security API failure
   earlier in the observed path. Use the syscall summarizer to keep ordinary
   baseline runs and future focused traces comparable without retaining
   pointer arguments.
3. If a separate concrete Windows behavior gap is established, verify it
   with an ordinary PE test before proposing a narrowly scoped Wine change.
   Rerun Player startup only when a relevant change is supported by evidence.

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
