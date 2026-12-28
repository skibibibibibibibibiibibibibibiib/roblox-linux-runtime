# Graphical integration

The Windows test application creates a resizable Win32 window, presents a
D3D11 swap chain and changes its clear color after keyboard or mouse input.
It reads back rendered pixels before presentation and after resizing. A
separate probe calls the existing v2 bridge.

Wine provides window management and input. Its windowing implementation
includes the [Win32 user layer](https://github.com/wine-mirror/wine/tree/master/dlls/win32u),
[X11 driver](https://github.com/wine-mirror/wine/tree/master/dlls/winex11.drv)
and [Wayland driver](https://github.com/wine-mirror/wine/tree/master/dlls/winewayland.drv).
DXVK supplies D3D11/DXGI through Vulkan. See the [DXVK project](https://github.com/doitsujin/dxvk).
The bridge remains opt-in and does not replace graphics or windowing DLLs.

## Build and run

The GUI build needs Clang, lld-link and Wine development headers and import
libraries. The defaults point to the Arch Wine package locations. Override
`WINE_INCLUDE` and `WINE_LIB` if needed.

```sh
make gui
```

For automated testing, provide Xvfb and the x64 DXVK DLL directory from an
existing DXVK release. Wine must be available on PATH or through `WINE`.

```sh
DXVK_X64=/path/to/dxvk/x64 make gui-test
```

Set `XVFB` to an Xvfb executable if it is not on PATH. The test creates a
temporary X display and Wine prefix, copies DXVK into the temporary
application directory and runs the Windows executable. Input is sent only to
the isolated display. The test verifies pixel readback, presentation, resize,
focus, keyboard and mouse events, window close, DXVK logs and Linux bridge
calls. It leaves the user's Wine prefix unchanged.

Set `GUI_SOFTWARE_VULKAN=1` to use the system Mesa lavapipe ICD for the test.
The default uses the available Vulkan driver. For a manually launched test,
keep `compatwin.dll` beside `window-test.exe`, start the v2 bridge server
and set `CR_BRIDGE_PORT` to its reported port. Configure DXVK in a separate
Wine prefix or place its x64 DLLs beside the executable and use Wine's
native DLL overrides.

## Verified environment

Wine 11.23, DXVK 3.2.1, Xvfb and Mesa lavapipe. The automated test exercises
Wine's X11 path. This isolated test does not cover KDE Wayland or NVIDIA hardware
presentation. See the hardware validation below. No DXVK or Wine binaries are bundled in the project.

The reported frame time includes message handling, rendering, presentation
and the loop sleep. It is an isolated software-renderer measurement and is
not a prediction of game performance. Frame counts and timings vary by run.

## Measured run

The final isolated run presented 552 frames, performed two pixel checks and
two swap-chain resizes, and received focus, keyboard and mouse events. The
window closed normally and the Linux bridge probe passed. The measured mean
loop time was 1,090 microseconds. This includes a 1 ms sleep and does not
measure GPU execution time alone. The v2 integration suite also passed after
the GUI test.

## Player scope

Roblox's [published requirements](https://en.help.roblox.com/hc/en-us/articles/203312800-Computer-Hardware-Operating-System-Requirements)
list 64-bit Windows 10/11 and DirectX 10 or higher feature-level support.
The D3D11 test establishes one graphics path. It does not establish Player
compatibility or playable experiences. The separate Player startup results are recorded in
[PLAYER_STARTUP.md](PLAYER_STARTUP.md).

## Native Wayland hardware validation

Run on a desktop with a Wayland session and NVIDIA tools available

```sh
DXVK_X64=/path/to/dxvk/x64 make hardware-test \
  HARDWARE_OUTPUT=/absolute/path/to/new-results-directory HARDWARE_SECONDS=120
```

Set `WINE`, `WINESERVER`, `WINE_INCLUDE` and `WINE_LIB` if using a
nonstandard Wine installation. The test opens visible windows on the current
desktop. It temporarily requests a borderless fullscreen window and then
restores it. Click the colored primary window and press A to verify physical
input. The test can also generate synthetic input when the primary window is
focused. It does not move the pointer.

The script unsets DISPLAY for the test process and checks the loaded Wine
Wayland driver and DXVK device log. It records frame timing, window events,
bridge calls, system-wide NVIDIA utilization and application CPU samples.
CPU percentages are relative to one logical core. The frame-time histogram
reports the lower bound of its 1 ms p95 bucket. GPU utilization includes
other desktop activity. The script keeps diagnostics if a run times out.

### Results on this machine

The final 120-second run passed all checks with Wine 11.23, DXVK 3.2.1,
KDE Wayland and an NVIDIA GeForce RTX 5070. The installed driver reported
620.85.02. DXVK created its device on the RTX 5070 and skipped llvmpipe.
The swap-chain log showed 632x446, 3840x2160 and 632x446 buffers during the
borderless fullscreen round trip. A second swap chain also rendered.

The primary window presented 19,197 frames. Mean loop frame time was
6.251 ms, the p95 bucket started at 6 ms and the maximum was 23.815 ms.
There were three resize events, seven focus gains and seven focus losses,
three key-down events and four mouse-down events. Input counts can include
synthetic events. The bridge probe succeeded and the process exited with
code zero.

Across 125 samples the application averaged 11.69% of one CPU core.
System-wide GPU utilization averaged 7.37% and peaked at 14%. GPU memory
usage averaged 2,590 MiB and peaked at 2,789 MiB. These numbers include
other desktop activity and are not gameplay benchmarks.

### Graphics diagnostics

DXVK reported unavailable refresh timing during some swap-chain transitions,
then reported 160 Hz when timing information was available. Its
[3.2.1 presenter](https://github.com/doitsujin/dxvk/blob/v3.2.1/src/dxvk/dxvk_presenter.cpp)
disables timing when the platform provides no refresh interval and handles
Wine QPC differences with a timestamp fallback on the NVIDIA driver.
DXGI also reported unavailable display color metadata and used blank
metadata. This test used SDR. HDR and precise presentation timing remain
unverified.

Wine reported that the optional Wayland data-control protocol was absent,
which can limit clipboard functionality. The logs also contain Wine
initialization messages. No graphics failure occurred in the final run.
The test's earlier shutdown timeouts were addressed by releasing swap chains
before destroying their windows and separating bridge handles from ordinary
Windows file handles.
