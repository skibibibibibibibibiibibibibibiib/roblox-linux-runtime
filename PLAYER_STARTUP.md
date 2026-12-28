# Player startup record

## Observed result

The official installer placed the official x64 Player in a dedicated Wine
11.23 prefix. It returned 7 and its log reported that the client did not
signal startup.

A direct Player launch and a launch through the Win32 process status helper
returned the Windows exit code **0xC00000BB (STATUS_NOT_SUPPORTED)**. A
Wine plus DXVK run with the v2 bridge active returned the same status as a
fresh Wine-only run. The two installed Player executables had identical
SHA-256 hashes.

## Last observable stage

Wine's targeted `+loaddll,+seh` trace showed the Player executable image and
Windows runtime modules loading. The helper created the process and retrieved
its status. No D3D11 or DXGI module load, bridge call or Player startup log
was observed. The trace contains no Wine `err:` records.

A Wine `NtRaiseHardError` stub notice appeared near process exit. The trace
does not establish that it caused the status. Image loading also does not
prove that the application's main entry point ran.

The exact cause remains unknown. No specific missing API, dependency failure
or independently reproduced Wine compatibility problem has been identified.
No login or gameplay was verified.

## Reproduction

The startup comparison and its findings are in
[STARTUP_COMPARISON.md](STARTUP_COMPARISON.md). To collect a scoped trace from
an initialized Wine prefix and an existing unmodified Player:

```sh
make process-status
python3 tools/player_trace.py \
  --wine /path/to/wine \
  --prefix /path/to/clean-prefix \
  --player /path/to/RobloxPlayerBeta.exe \
  --helper build/process-status.exe \
  --output /tmp/roblox-player-trace
```

Use a dedicated Wine prefix without DXVK or the project bridge configured.
The trace helper does not install or modify the Player. It removes bridge
and DXVK environment variables for the run, captures Wine loader and
exception records, and writes a compact summary plus a redacted local log.
Review diagnostic data before sharing it.

To repeat the fresh-prefix installer comparison, use
`tools/clean_baseline.py`. It requires Wine, wineserver, a process status
helper and a new prefix path.
