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
- A controlled upstream Wine version comparison: vanilla 11.22 and 11.23
  source builds used identical x86-64 settings. The same Player hash returned
  `0xC00000BB` in three fresh-prefix runs per release; the ordinary x64 PE
  reached its expected sentinel under both. The result does not support a
  11.23-specific regression.
- A focused review of the 11.22-to-11.23 ordinary loader/runtime source
  changes and a Windows x64 memory-management PE control. The control passed
  reserve, commit, protect, decommit, recommit and query on both Wine builds;
  the Player evidence does not establish that sequence. No cause or fix was
  identified.

## Next

1. Check whether an unchanged Player baseline launch already produced an
   application-provided, coarse startup diagnostic (for example, an ordinary
   initialization stage/error record). Keep this to existing diagnostic
   output, redact local paths, and exclude protected/security details. Do not
   add another API allowlist, inspect code, or repeat the Wine version sweep.
   If there is no such signal, pause Player startup probing until new direct
   evidence identifies an ordinary Windows API behavior to reproduce.

The 11.22-to-11.23 source-difference route is closed. The FLS missing-export
lookup, Wine hard-error stub, and memory-management source changes remain
unlinked to the Player's decision.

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
