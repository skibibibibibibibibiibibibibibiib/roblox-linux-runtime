# Player compatibility scope

Roblox's [published requirements](https://en.help.roblox.com/hc/en-us/articles/203312800-Computer-Hardware-Operating-System-Requirements)
list 64-bit Windows 10 or 11 and DirectX 10 or higher feature-level support
for the Windows app. Roblox does not list Linux as supported. The official
[installation guide](https://en.help.roblox.com/hc/en-us/articles/204473560-How-to-Install-and-Play-Roblox)
describes launching an experience from a browser.

The hardware test verifies one D3D11 presentation path through Wine and
DXVK on the RTX 5070. It does not establish which graphics API a particular
Player build selects or whether it starts successfully.

## Remaining integration work

| Area | Current evidence | Next ordinary test |
|---|---|---|
| Graphics | D3D11 clear, readback, presentation, resize and input tested | Shader and texture rendering, device recreation |
| Windowing | Native Wayland windows and borderless round trip tested | Relative mouse motion, multi-monitor and DPI changes |
| Audio | Not tested | WASAPI playback and device changes |
| Browser handoff | Launcher accepts Roblox URI arguments | KDE desktop URI dispatch in a disposable test profile |
| Windows runtime | Selected synchronization and time calls tested | File, process and memory operations through Wine |
| Network and web | Not tested with Player | Ordinary HTTPS and WebView application tests |
| Player | Startup failed | Installer placed the Player on disk; direct launches returned STATUS_NOT_SUPPORTED |

These are candidate tests for a Windows desktop runtime. The public
requirements do not establish that the Player uses every listed API.
Wine supplies the general Windows APIs; the project bridge remains opt-in.
Any compatibility restriction must be respected. The project includes no
Player binary changes or protection overrides.

The Player startup result is described in
[STARTUP_COMPARISON.md](STARTUP_COMPARISON.md). No specific missing API
has been identified and no gameplay has been verified.
