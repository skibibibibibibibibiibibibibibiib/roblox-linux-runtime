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
- Existing official installer logs report `InstallerFailedToLaunchClient`
  after about 99 seconds without a startup signal. They name no API or signal
  mechanism. A small ordinary parent/child PE completed a named-event
  handshake under Wine 11.23; this is not known to be the installer protocol.

## Next

1. Pause Player startup probing. Resume only if a future unchanged launch
   naturally emits an ordinary application/runtime diagnostic, or reliable
   public documentation identifies the startup signal and its expected Win32
   API behavior. The current installer message is too coarse to justify
   another API probe or compatibility change.

The 11.22-to-11.23 source-difference route is closed. The FLS missing-export
lookup, Wine hard-error stub, memory-management source changes, and installer
registry warning remain unlinked to the Player's decision. No graphics
initialization, login or gameplay has been verified.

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
