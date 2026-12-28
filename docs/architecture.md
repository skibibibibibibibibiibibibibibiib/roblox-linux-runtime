# Architecture decisions

## Delegate the Windows environment to Wine

Wine owns PE loading, module resolution, Windows process and thread services,
window management and input. The project uses Wine's normal application
execution path. Wine's [ntdll](https://github.com/wine-mirror/wine/tree/master/dlls/ntdll),
[kernelbase](https://github.com/wine-mirror/wine/tree/master/dlls/kernelbase)
and [server](https://github.com/wine-mirror/wine/tree/master/server) are
useful upstream reference points. Reimplementing these facilities would
duplicate a large existing runtime.

DXVK translates D3D11 and DXGI calls to Vulkan. Wine's platform drivers
provide desktop integration. The graphical test verifies a particular
rendering path and does not establish Player compatibility.

## Keep the Linux bridge opt-in

The native libraries expose a C interface for timing, encoding and selected
Win64 synchronization operations. Windows test DLLs forward requests to a
Linux service. Bridge v2 uses loopback connections, a control connection
per process and a request connection per operation. Registered handlers
dispatch requests and session cleanup releases owned events.

The test DLL is imported explicitly by test applications. The bridge does
not replace Wine's system DLLs. Wine remains responsible for ordinary
Win32 calls. The v1 shared-file bridge remains for regression coverage.

## Bound the prototype

V2 uses a worker per connection, caps finite waits at 60 seconds and does
not reconnect an existing client after a server restart. It supports
unnamed events owned by the session. These limits make it suitable for
local integration tests and leave production hardening open.

## Dependency and protection boundaries

Wine and DXVK are installed separately. No upstream implementation is
vendored. The review of TuxBlox, Quadra and Rosemary found no compatible
component to replace Wine for PE/Win32 execution; details and exact reviewed
revisions are in [upstream project review](upstream-project-review.md). No
upstream source was copied. If code is incorporated or redistributed later,
review the specific file licenses and retain required notices. The project
source license remains to be chosen.

Official Player binaries are never modified. The project does not bypass,
disable or interfere with application protections. A generic startup status
does not establish the cause of failure.

## Keep system DLL fixes in Wine

Wine owns ordinary Windows API exports and their behavior. The startup
investigation observed and independently reproduced a missing dynamic lookup
for `FlsGetValue2` in Wine 11.23 while standard FLS operations passed. This
project does not add a bridge shim for that export. An ordinary test DLL also
completed process attach after the missing lookup, which shows the lookup
alone is not unconditionally fatal to Wine's loader. The current evidence
does not establish how the Player DLL handles the null result or tie the
lookup to the Player exit. If a concrete behavior gap is established, a
narrowly scoped Wine implementation and focused Wine tests are the appropriate
candidate.
