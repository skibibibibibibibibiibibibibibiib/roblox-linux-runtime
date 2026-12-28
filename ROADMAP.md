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
  filesystem/registry metadata allowlists without retaining arguments or
  pointers. The registry status trace is independently calibrated with
  ordinary x64 PEs, including a DLL-attach probe.

## Next

1. Track the work in [issue #1](https://github.com/skibibibibibibibibiibibibibibiib/roblox-linux-runtime/issues/1).
   Stop adding API categories unless new evidence selects one. The registry
   profile preserved `0xC00000BB` in two fresh-prefix Player runs and observed
   only two `RegOpenKeyExW` calls and one `RegCloseKey` before WinSta. The
   `0x2` result matches the documented missing-key behavior and passed an
   ordinary PE reproduction under Wine 11.23. No selected registry call
   appeared inside or after WinSta. The incomplete Player attach remains
   unexplained.
2. Evaluate a bounded, minimally perturbing way to sample ordinary user-mode
   execution at Wine API boundaries without recording instruction pointers,
   arguments, module inventories or protected code. Start with a feasibility
   test that can confirm whether sampling changes the baseline exit. The
   current development checkout has neither `perf` nor `bpftrace`; no sampling
   result is claimed yet. If a safe sampling scope cannot be established,
   keep the boundary unresolved rather than instrumenting arbitrary Player or
   anti-cheat code.
3. For any concrete ordinary API failure, build an independent Windows x64 PE
   under Wine 11.23 and compare it with reliable Windows documentation or a
   Windows reference test. Only a relevant demonstrated mismatch justifies a
   narrow Wine-compatible fix and regression test. The FLS missing-export
   lookup and Wine hard-error stub remain unlinked to the Player's decision.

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
