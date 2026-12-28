# Player startup record

## Observed result

The official installer was run in a dedicated Wine 11.23 prefix on KDE
Wayland. It placed the official x64 Player in the prefix. The installer
returned 7 and its log reported that the client did not signal startup.

A direct Player launch returned Unix exit status 187. A second launch using
the standard Win32 process-status helper returned the full Windows exit code
**0xC00000BB (STATUS_NOT_SUPPORTED)**. A repeat with the v2 bridge server
running returned the same status.

No DXVK log was created for these launches. There is no evidence of D3D11
device creation or a bridge API call by the Player. The separately verified
RTX 5070/Wayland D3D11 test therefore does not establish Player graphics
initialization.

The status is generic. The captured logs do not identify a specific missing
Windows API or establish the cause of the exit. No protection mechanism or
Player binary was modified. No compatibility shim was added on the basis of
an unconfirmed cause.

## Next implementation task

Obtain a documented, ordinary Windows API failure or a minimal independent
reproduction that returns the same status. Implement and test the specific
capability in Wine or the project only once the failure is identified.
If the application rejects the environment as a protected-client policy,
respect that boundary.

## Reproduction

Build the status helper using `make process-status` with the Wine development
paths configured as in [GUI.md](GUI.md). The startup runner accepts an
existing official Player path and the helper:

```sh
python3 tools/player_startup.py \
  --wine /path/to/wine --wineserver /path/to/wineserver \
  --dxvk /path/to/dxvk/x64 --prefix /path/to/dedicated-prefix \
  --player /path/to/RobloxPlayerBeta.exe \
  --status-helper build/process-status.exe --output /path/to/new-results
```

The helper uses CreateProcessW and GetExitCodeProcess with the ordinary
`-app` launch argument. The runner starts the local bridge service and
configures DXVK in the dedicated prefix. It does not inject the bridge into
the Player. An authenticated experience launch was not tested.
