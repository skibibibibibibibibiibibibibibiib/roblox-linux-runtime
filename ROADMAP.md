# Roadmap

This is a working plan. Update it when tests establish new results.

## Verified

- Native timing, Unicode and selected Win64 event operations.
- Windows x64 test clients calling the Linux bridge under Wine.
- V2 concurrent requests, disconnect cleanup and system time dispatch.
- D3D11 test presentation and input under Wine and DXVK, including the
  RTX 5070 KDE Wayland hardware run.

## Next

1. Track the work in [issue #1](https://github.com/skibibibibibibibibiibibibibibiib/roblox-linux-runtime/issues/1).
   A same-prefix ordinary DLL probe now confirms that a missing
   `FlsGetValue2` lookup can complete successfully during `DLL_PROCESS_ATTACH`
   on Wine 11.23. The Player lookup occurs during
   `RobloxPlayerBeta.dll` process attach, but its use of the null result is
   unknown.
2. Continue tracing what the Player does after the lookup and what its attach
   routine requires next. Relay logging shows a null result followed by
   memory-protection calls, but it changes the exit status. Compare call
   sequence evidence with lighter baseline traces; distinguish a required API
   contract from an optional lookup.
3. If a specific Windows behavior gap is established, propose a focused Wine
   `kernelbase.dll` implementation and ordinary PE test. Rerun Player startup
   only when a relevant change is supported by evidence.

## Later, when justified

- Extend bridge lifecycle and transport only as required by real clients.
- Add focused ordinary Windows tests for file, process and memory behavior
  as concrete compatibility needs emerge.
- Expand graphics coverage to textures, shaders and device recreation.
- Evaluate remaining desktop integration and audio after startup work.

No Player login or gameplay has been verified.
