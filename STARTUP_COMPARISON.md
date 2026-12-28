# Player startup comparison

## Results

| Configuration | Windows process created | Windows exit status | DXVK evidence |
|---|---|---|---|
| Wine 11.23, DXVK, bridge server | Yes | 0xC00000BB | No log |
| Fresh Wine 11.23 prefix, Wine graphics, no bridge | Yes | 0xC00000BB | Not enabled |

The two installed Player executables had the same SHA-256. Both installers
returned 7. Both process-status helpers successfully created the Player process
and retrieved its exit status.

The bridge-enabled server recorded no client connection or API call. The
Player was not configured to import the project DLL. There is no evidence
that the Player loaded it. The bridge-free result shows that the bridge and
DXVK are not required to reproduce the exit.

## Last confirmed stage

The installer placed the executable on disk. CreateProcessW returned a
process handle. The process exited before any observed graphics initialization
or Player startup log. Creation of a process handle does not prove that the
application entry point ran.

## Unknown

0xC00000BB is STATUS_NOT_SUPPORTED. The available ordinary startup errors do
not identify a failing API or establish whether Wine, a dependency or the
application selected the status. The comparison does not establish a
protection-related cause either.

No targeted loader or exception tracing of the protected executable was
performed. No speculative shim was added.

## Next actionable task

Use a documented Windows capability failure or an independent minimal
application that reproduces the same failure to identify an implementable
API gap. Test any demonstrated gap independently before changing the runtime.
Respect any application protection or platform policy boundary.

The clean comparison can be repeated with
`tools/clean_baseline.py`. It requires a new prefix path, Wine, wineserver
and the built `process-status.exe`.
