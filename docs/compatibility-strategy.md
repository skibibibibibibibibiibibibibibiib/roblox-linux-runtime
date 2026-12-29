# Compatibility strategy review

Reviewed 2026-12-29. This is a strategy decision, not a Player launch test.
No Roblox executable was run and no protected code or security behavior was
examined.

> Update: the Player reports "Wine is not supported." before exiting. See
> [the result](../STARTUP_COMPARISON.md#the-players-exit-message). The blocker
> is a deliberate check in the Player, so the Wine route depends on Roblox.

## What is documented

Roblox's [computer requirements](https://en.help.roblox.com/hc/en-us/articles/203312800-Computer-Hardware-Operating-System-Requirements)
say that the PC Player installs on 64-bit Windows 10 and Windows 11, requires
DirectX 10 or higher feature-level support, and is not supported on Linux.
Roblox's [install/play instructions](https://en.help.roblox.com/hc/en-us/articles/204473560-How-to-Install-and-Play-Roblox)
describe a browser-to-Player launch flow for PC. Those pages define the
supported platform boundary. They do **not** say that Wine is technically
blocked, explain this project's `0xC00000BB` result, or define the installer
startup signal.

[Wine](https://www.winehq.org/?page=faq) implements Windows APIs as a
compatibility layer on POSIX systems. The Wine project directs application
questions to its [Application Database and bug tracker](https://www.winehq.org/help),
which track results for specific applications and versions. Wine being able
to run ordinary PE programs does not establish that it implements every
behavior used by this Player build.

[Valve describes Proton](https://partner.steamgames.com/doc/steamhardware/proton?language=english)
as a Steam compatibility tool built from a modified Wine plus graphics
implementations. Its support material describes compatibility work and
validation in a title-by-title developer context; some runtime components
require publisher-side configuration. This is a general limitation of the
Proton support model, not evidence about Roblox's internal behavior. The
[Proton source README](https://github.com/ValveSoftware/Proton) likewise
describes Proton as a tool for the Steam client. Proton is a possible Wine
distribution, not a different Windows ABI or a documented Roblox support
path.

## What this project's results establish

- The unchanged Player process is created and exits with
  `0xC00000BB` under Wine 11.22 and 11.23. Three clean-prefix runs per version
  matched. The ordinary startup PE reached its entry point on both.
- The installer logged `InstallerFailedToLaunchClient` after about 98–99
  seconds. That message does not identify a Windows API, return value, or
  signal protocol. No Player runtime log or crash dump was found.
- Existing ordinary PE controls pass for selected process/event startup,
  memory, and registry behavior. They cover only those exact tests.
- The synthetic D3D11 test presented through DXVK on the target NVIDIA/KDE
  Wayland setup. The Player exits before observed D3D11 or DXGI initialization.
- The Player failed with both the bridge and DXVK disabled. No bridge calls
  were recorded in the bridge-enabled run.

These observations make the current blocker an **unresolved early startup
failure**, not a demonstrated Wine API defect or graphics problem. The exit
status name alone does not identify who selected it or why. A shared Wine
limitation, an application-side decision, an unobserved dependency, and a
platform-specific requirement remain hypotheses. No one of them is established
by the available logs.

## Architecture disposition

| Component | Decision | Reason |
|---|---|---|
| Wine PE loader, DLLs, process/runtime and windowing | Keep as the execution backend | It is the only project component that currently executes the official Windows PE and supplies its Windows API surface. Do not replace it with a new PE/runtime implementation. |
| DXVK and Wine graphics integration | Keep as a validated secondary path | Synthetic D3D11 rendering works on the target hardware. It is not on the observed failing startup path yet, so defer graphics work until a Player graphics milestone exists. |
| Native C++ timing/Unicode/synchronization and bridge v2 | Keep as an optional test subsystem; do not expand as Player compatibility | Test PEs explicitly call the bridge. The Player has not been shown to load or call it, and failure reproduces without it. It is not an API interception layer. |
| KDE launcher and desktop integration | Keep thin and accurate | It supplies user-facing launch plumbing, not missing Windows behavior. Avoid polishing it as launch progress while the client exits before its interface. |
| Sanitized startup summaries and ordinary PE regressions | Keep current evidence; freeze broad tracing | The records preserve the known result and the PE tests guard specific contracts. Do not add more trace profiles or compatibility probes without a documented candidate. |

No current component needs deletion. The main change is how the bridge,
launcher, graphics tests, and diagnostics are described: they are useful
integration assets, but they are not currently making the Player compatible.

## TuxBlox, Quadra, and reuse

The current [TuxBlox repository page](https://github.com/tuxblox/tuxblox)
contains a prominent notice that Player support is still in progress and
currently says Studio is supported. Its README also describes a Wine/Proton-
based bundled runtime, patch inputs, session management, and component
licensing. Those are useful packaging and maintenance patterns, but the
project's own Player status is not evidence that the official Windows Player
starts there. TuxBlox project code is GPL-3.0-or-later and the bundle carries
separate Wine/Proton/component terms. This repository has no selected source
license, so no TuxBlox source should be copied in this milestone.

[Quadra](https://github.com/QuadraHQ/Quadra) is a Rust bootstrapper for the
macOS Roblox Player/Studio path using Rosemary. Its session supervision,
prefix selection, process tracking, and tests are useful design references.
It does not supply a Windows PE or Win32 runtime. Quadra is MIT-licensed, so
source reuse would be legally possible with its copyright and license notice
preserved, but no code is needed for the present blocker. Rosemary and
Microlift are a separate macOS/Mach-O route and do not replace Wine for this
Windows Player target. No code from these projects has been copied or
adapted.

## Viability and risks

The Wine-based architecture is technically coherent for the requested form
of execution: it runs an unmodified Windows PE in a Linux process and uses
Linux desktop/graphics services. The synthetic window and D3D11 tests validate
those lower layers independently. That is a real foundation, but it does not
make the Roblox Player viable by itself.

The public platform requirement is the main viability risk: Linux has no
Roblox support commitment. The second risk is evidentiary: the current
startup status has no API-level explanation, so implementing broader Win32
surface area would be guesswork. A third risk is a requirement that can only
be addressed by Roblox's own supported-platform/runtime decisions. Such a
case cannot be solved legitimately by disguising Wine or changing security
behavior, both of which are outside this project's boundaries. These risks
are not proof that the Player is deliberately blocked or technically
impossible under Wine.

The project should therefore continue as a **conditional Wine integration
effort**, not promise that ordinary API additions will unlock Roblox. Keep
Wine as the backend, upstream any future confirmed ordinary API fix with a
small PE conformance test, and leave the application-side cause unresolved
until evidence names a behavior. Do not migrate to Proton solely because its
bundle contains more game-oriented components; no current evidence connects
those components to this pre-graphics failure.

The most promising legitimate route toward the interface is a Roblox-provided
supported path or a vendor-provided ordinary startup contract that can be
tested without touching protected behavior. No public information reviewed
here provides either. Without it, maintaining the verified Wine integration
and waiting for naturally available, non-sensitive failure evidence is more
defensible than broadening the API surface or collecting deeper traces. This
is a practical stop condition, not evidence that the goal is impossible.

## Next milestone: compatibility evidence gate

Do not run the Player again or add compatibility code in this milestone. The
gate is met only when one of these evidence packages exists:

1. Roblox publishes or provides a supported Linux/Wine path and its
   requirements; or
2. an unchanged run naturally provides a coarse, non-sensitive diagnostic
   that names an ordinary Windows API and result, with a reliable Windows
   contract for comparison.

If the second branch occurs, create one minimal ordinary x64 PE for that
contract and establish a reproducible Wine difference before proposing a
fix. If neither branch becomes available, record the project as blocked on
vendor support or better application diagnostics and keep the existing
working integration tests maintained. Success for this milestone is a
documented evidence-based go/no-go decision, not more logs or a claimed
Roblox launch.
