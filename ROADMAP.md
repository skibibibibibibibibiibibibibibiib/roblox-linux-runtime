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
   Confirm runtime availability and behavior of the missing `FlsGetValue2`
   export. The Windows SDK declares it for Windows 10 targets. The standalone
   probe shows it is absent in Wine 11.23 while ordinary FLS operations succeed.
2. Determine whether the Player relies on that lookup or treats it as an
   optional optimization. Its presence in the trace does not establish a
   connection to the exit status.
3. If a Windows reference confirms a specific compatibility gap, propose a
   focused Wine `kernelbase.dll` export and test. Rerun Player startup only
   when a relevant change is supported by evidence.

## Later, when justified

- Extend bridge lifecycle and transport only as required by real clients.
- Add focused ordinary Windows tests for file, process and memory behavior
  as concrete compatibility needs emerge.
- Expand graphics coverage to textures, shaders and device recreation.
- Evaluate remaining desktop integration and audio after startup work.

No Player login or gameplay has been verified.
