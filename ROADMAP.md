# Roadmap

This is a working plan. Update it when tests establish new results.

## Verified

- Native timing, Unicode and selected Win64 event operations.
- Windows x64 test clients calling the Linux bridge under Wine.
- V2 concurrent requests, disconnect cleanup and system time dispatch.
- D3D11 test presentation and input under Wine and DXVK, including the
  RTX 5070 KDE Wayland hardware run.

## Next

1. Identify a documented Windows capability failure with an independent
   minimal reproduction. The Player's `STATUS_NOT_SUPPORTED` alone does not
   identify the failing component.
2. Implement or report the demonstrated gap in the appropriate component.
   Add a Windows integration test and rerun the existing suites.
3. Recheck unmodified Player startup only when a relevant fix is supported
   by evidence. Record the observed result and stop at protection boundaries.

## Later, when justified

- Extend bridge lifecycle and transport only as required by real clients.
- Add focused ordinary Windows tests for file, process and memory behavior
  as concrete compatibility needs emerge.
- Expand graphics coverage to textures, shaders and device recreation.
- Evaluate remaining desktop integration and audio after startup work.

No Player login or gameplay has been verified.
