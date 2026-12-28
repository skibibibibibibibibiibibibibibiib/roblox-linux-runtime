# Upstream project review

This review examined source, build files, tests and license declarations at
the following pinned commits. The checkouts used for review stayed outside
this repository.

| Project | Source snapshot | Declared project license |
| --- | --- | --- |
| [TuxBlox](https://github.com/tuxblox/tuxblox) | `aa4613bbe53dd30e502ffbc684569f84f4ebfb22` (2026-12-27) | GPL-3.0-or-later for project code; its Wine base is LGPL-2.1-or-later; its Proton-derived distribution and other bundled components have separate notices |
| [Quadra](https://github.com/QuadraHQ/Quadra) | `6b661b47a17aa27c038952e4d0eb186cb81abf8b` (2026-12-22) | MIT, from the repository's `LICENSE` |
| [Rosemary](https://github.com/microlift/rosemary) | `a1003ee2da928d18adbd7b0bfcce4e01f524be7b` (2026-12-28) | GPL-3.0-only, from the workspace manifest and `LICENSE` |
| [Microlift](https://github.com/microlift/microlift) | Revision `792d230de038af8822c4d68e11ba10e1454b8612`, pinned by the reviewed Rosemary manifest | GPL-3.0-only in its Cargo manifest |

## TuxBlox

TuxBlox builds a product around a separately maintained Wine/Proton
compatibility layer. The repository has distinct launcher, installer,
compatibility, UI, WebKit and support-tool components. Its Makefiles build and
stage Wine, DXVK, vkd3d and other dependencies, apply local patches, and carry
third-party license texts into the packaged runtime. The compatibility layer
is a real upstream-derived runtime, rather than a collection of replacement
Win32 functions. Its README at this snapshot says Roblox Studio is supported
and Player support is in progress.

The source also contains Rosemary and a separate macOS app path. That path does
not replace Wine for PE/Win32 execution. We keep the official Windows Player
as this project's target and do not treat a macOS client path as Player
compatibility evidence.

The [contribution guide](https://github.com/tuxblox/tuxblox/blob/aa4613bbe53dd30e502ffbc684569f84f4ebfb22/CONTRIBUTING.md)
calls for changes to Windows behavior to live in the Wine layer, and for
dependency changes to use maintained patch inputs rather than editing
dependency submodules. Its build uses Podman and pinned source inputs; the
guide estimates a first full build at 50 GB and one to two hours. It describes
smoke and component tests. Those heavyweight upstream builds and tests were
inspected but not run as part of this project. The upstream [build rules](https://github.com/tuxblox/tuxblox/blob/aa4613bbe53dd30e502ffbc684569f84f4ebfb22/Makefile)
stage Wine, vkd3d and DXVK and retain third-party license texts. TuxBlox's
[`dist.LICENSE`](https://github.com/tuxblox/tuxblox/blob/aa4613bbe53dd30e502ffbc684569f84f4ebfb22/third_party_licenses/proton/dist.LICENSE)
describes the Proton-derived distribution as GPLv3 and lists component-level
licenses (including zlib/libpng for DXVK and LGPL 2.1 for vkd3d-proton). The
license boundary is therefore per component, not a single license for the
whole bundle.

Useful decisions for this project are to keep Wine as the execution backend,
make integration changes at a clearly owned boundary, preserve upstream
notices, and test observable behavior with ordinary Windows executables. We
will not copy TuxBlox code because our repository has not selected a project
license and the relevant source includes GPL and LGPL components with distinct
conditions.

## Quadra and Rosemary

Quadra is a Rust desktop launcher and session manager. Its launch backend
selects a Rosemary runner, chooses a per-client prefix, starts a process group,
captures logs, tracks process exit, and routes later sign-in links to a
running session. Its CI runs formatting, Clippy and Cargo tests; its installer
also has a local HTTP-fixture test. These are useful integration and test
patterns.

Quadra's [Player packaging code](https://github.com/QuadraHQ/Quadra/blob/6b661b47a17aa27c038952e4d0eb186cb81abf8b/src/backend/roblox.rs)
requests the `MacPlayer` channel and `RobloxPlayer.zip`, then uses a
`RobloxPlayer.app` bundle. Its [launch backend](https://github.com/QuadraHQ/Quadra/blob/6b661b47a17aa27c038952e4d0eb186cb81abf8b/src/backend/launch.rs)
starts the selected Rosemary runner and supervises the process. This verifies
that the project is a macOS-client route, not a Windows Player route.

Rosemary loads and links Mach-O images and reimplements Darwin APIs and Apple
frameworks, with an x86-64 execution backend based on [Microlift](https://github.com/microlift/microlift).
The reviewed Rosemary manifest pins Microlift at `792d230de038af8822c4d68e11ba10e1454b8612`.
Microlift lifts x86-64/AArch64 instructions into Cranelift IR; it does not
provide PE loading or Win32 imports. It is an
experimental macOS compatibility runtime. Rosemary's [Windows notes](https://github.com/microlift/rosemary/blob/a1003ee2da928d18adbd7b0bfcce4e01f524be7b/docs/windows.md)
describe building Rosemary for Windows to run macOS guests, including under
Wine; they do not describe a Win32 compatibility layer. Therefore neither
Quadra nor Rosemary provides a PE loader, Win32 DLL set or Windows Player
compatibility backend that can replace our existing Wine dependency.

Quadra's [MIT license](https://github.com/QuadraHQ/Quadra/blob/6b661b47a17aa27c038952e4d0eb186cb81abf8b/LICENSE)
permits reuse when its copyright and license notice are preserved. Rosemary's
workspace declares GPL-3.0-only in its [Cargo manifest](https://github.com/microlift/rosemary/blob/a1003ee2da928d18adbd7b0bfcce4e01f524be7b/Cargo.toml)
and includes the corresponding `LICENSE`. Microlift's [manifest](https://github.com/microlift/microlift/blob/main/Cargo.toml)
also declares GPL-3.0-only. No code was copied from these projects, so this
repository did not import their source or license files. The process
supervision and test-layout ideas above are architectural references, not
adapted source code.

## Reuse and licensing decision

No third-party source code was copied or modified in this milestone. The new
Wine trace summarizer is original project code. This repository still has no
chosen project license; that decision is needed before adding source from
another project, including MIT-licensed source. Links and pinned revisions
above identify the material that informed the architecture review.

The current execution boundary remains:

```text
official Windows PE -> Wine loader and Win32 implementation -> Linux desktop
                         DXVK for D3D11/DXGI when requested
                         opt-in bridge only for explicit test imports
```

The bridge is not a replacement DLL set and does not intercept the Player.
Our startup findings remain documented in
[`STARTUP_COMPARISON.md`](../STARTUP_COMPARISON.md).
