# Player startup comparison

## Results

| Configuration | Windows process created | Windows exit status | DXVK records | Bridge sessions / calls |
|---|---:|---|---|---:|
| Wine 11.23, DXVK, v2 bridge server | Yes | `0xC00000BB` | None | 0 / 0 |
| Fresh Wine 11.23 prefix, no bridge or DXVK | Yes | `0xC00000BB` | Not enabled | Not enabled |
| Fresh Wine prefix with loader / exception trace, no bridge or DXVK | Yes | `0xC00000BB` | No D3D11 or DXGI module load | Not enabled |

The installed Player executables in the first two configurations had identical
SHA-256 hashes. Both installers returned 7. The process status helper created
a child process, waited for it and retrieved its full Windows exit code.

The clean comparison does not enable DXVK or the bridge. In the bridge run,
the server was active but recorded no client connection or API call. The
Player was not configured to import the project DLL.

## Targeted Wine trace

A new isolated Wine prefix was initialized for the trace. Wine 11.23 ran the
unchanged Player with `WINEDEBUG=+loaddll,+seh` through the process status
helper. The helper received a process identifier and reported
`0xC00000BB`.

Wine logged the Player executable image and Windows runtime modules loading.
There were no `err:` records in the captured trace. Neither `d3d11.dll` nor
`dxgi.dll` was logged as loaded. The final logged application-side event
included a Wine `NtRaiseHardError` stub notice. That notice is an observation
near process exit. The trace does not show that the stub caused the exit or
that the application received a particular return value from it.

Loading the image and modules does not prove that the Player reached its
main entry point. No bridge call, graphics initialization or Player startup
log was observed. No login or gameplay was attempted.

## What is established

- Wine can create the Player process and the status helper can retrieve its
  exit code.
- The same exit status occurs with and without the bridge and DXVK.
- Both tested Player files are byte-identical.
- The Player process exits before any observed D3D11 or DXGI initialization.
- No concrete failed import or API has been identified.

## What remains unknown

The observed status is `STATUS_NOT_SUPPORTED`. Available evidence does not
identify whether Wine, a dependency or the application selected it. The
nearby `NtRaiseHardError` stub log is not enough to establish the cause.
No independently reproducible API failure has been demonstrated. These
results do not establish a protection-related cause.

No speculative shim was added. Roblox binaries and security mechanisms were
left unchanged.

## Next actionable task

Use the trace to guide a focused review of the early Wine loader and runtime
events. Determine whether any documented capability failure can be reproduced
by an ordinary minimal Windows executable. Treat the `NtRaiseHardError`
notice as a lead to verify, not as a diagnosis. Implement a compatibility
change only after a specific behavior and its impact are independently
established.

## Reproduction

The original fresh-prefix comparison can be repeated with
`tools/clean_baseline.py`. It initializes a new Wine prefix, runs the
official installer from `~/Downloads/RobloxPlayerInstaller.exe` and uses the
Win32 process status helper. The installer and Wine require network and local
runtime access for this run.

For a loader and exception trace, use the already initialized isolated prefix
and the unmodified Player executable:

```sh
make process-status
python3 tools/player_trace.py \
  --wine /path/to/wine \
  --prefix /path/to/clean-prefix \
  --player /path/to/RobloxPlayerBeta.exe \
  --helper build/process-status.exe \
  --output /tmp/roblox-player-trace
```

The trace output is diagnostic data. Keep it local until reviewed and
sanitized.
