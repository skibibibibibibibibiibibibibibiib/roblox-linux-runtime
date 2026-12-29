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
- A targeted Wine 11.23 check observed `msvcrt.dll` and `ucrtbase.dll` on the
  Player target thread and no missing CRT module from the allowlist. An
  independent x64 PE resolved UCRT `malloc`, `memcpy`, `strlen`, and `free`.
  This clears only basic module/import resolution; normal CRT startup remains
  untested and no Player cause was found.

## Next

1. Keep the existing Wine integration and test suite maintained. Do not add
   more tracing or compatibility shims based only on the unresolved Player
   exit. The basic CRT module/import path is no longer a useful lead; return
   to it only if a concrete startup diagnostic identifies a CRT contract.
2. Reopen compatibility work only if Roblox documents a supported Linux/Wine
   path, or a naturally emitted non-sensitive diagnostic identifies an
   ordinary Windows API and result that can be compared against a reliable
   Windows contract. Then reproduce that contract with a minimal ordinary
   x64 PE before proposing a narrowly scoped fix.

The 11.22-to-11.23 source-difference route is closed. The FLS missing-export
lookup, Wine hard-error stub, memory-management source changes, and installer
registry warning remain unlinked to the Player's decision. No graphics
initialization, login or gameplay has been verified.

The strategic assessment is in
[compatibility strategy review](docs/compatibility-strategy.md). Linux is
outside Roblox's published PC support boundary, but that does not prove the
Wine route is technically impossible. The current project is a conditional
integration effort with an unresolved pre-graphics blocker, not a confirmed
compatibility fix in progress.

The architecture and licensing review of TuxBlox, Quadra and Rosemary is
recorded in [upstream project review](docs/upstream-project-review.md). No
third-party source was copied; Wine remains the Win32 backend.

## Later, when justified

- Preserve the bridge as an independently tested integration subsystem; only
  extend it when a real client or supported compatibility need requires it.
- Expand graphics coverage after the Player reaches a graphics milestone.
- Revisit broader Win32, desktop integration and audio work only after a
  concrete dependency is established.

No Player login or gameplay has been verified.
