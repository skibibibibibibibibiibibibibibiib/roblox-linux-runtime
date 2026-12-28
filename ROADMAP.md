# Roadmap

This is a working plan. Update it when tests establish new results.

## Verified

- Native timing, Unicode and selected Win64 event operations.
- Windows x64 test clients calling the Linux bridge under Wine.
- V2 concurrent requests, disconnect cleanup and system time dispatch.
- D3D11 test presentation and input under Wine and DXVK, including the
  RTX 5070 KDE Wayland hardware run.

## Next

1. Track this work in [issue #1](https://github.com/skibibibibibibibibiibibibibibiib/roblox-linux-runtime/issues/1). Review the early loader trace
   and determine whether any documented
   Windows capability failure can be reproduced with an ordinary minimal
   executable. The `NtRaiseHardError` stub notice is a lead only.
2. If a specific behavior is reproduced, identify whether Wine or this
   project owns it. Add a focused Windows integration test before changing
   the runtime.
3. Repeat unmodified Player startup only when evidence supports a relevant
   change. Record the result and respect application protection boundaries.

## Later, when justified

- Extend bridge lifecycle and transport only as required by real clients.
- Add focused ordinary Windows tests for file, process and memory behavior
  as concrete compatibility needs emerge.
- Expand graphics coverage to textures, shaders and device recreation.
- Evaluate remaining desktop integration and audio after startup work.

No Player login or gameplay has been verified.
