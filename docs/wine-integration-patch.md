# Wine integration patch: `FlsGetValue2`

This project carries a small local patch for Wine 11.23 because the Player's
earlier sanitized loader trace showed a `FlsGetValue2` lookup failing in
`kernelbase.dll`. The patch adds the API to Wine's existing FLS path; it does
not replace Wine's PE loader, runtime, or process infrastructure.

The public reference used for the API distinction is a C++ standards paper
that describes `FlsGetValue2` on Windows 11 24H2 and later as leaving
`LastError` unchanged. Microsoft's `FlsGetValue` documentation defines the
underlying per-fiber FLS slot behavior. The available public references are
not a Microsoft Learn page specifically for `FlsGetValue2`, so this is a
narrow implementation based on those references and Wine's existing FLS
backend rather than a claim of full native conformance:
[P4506r0](https://www.open-std.org/jtc1/sc22/wg21/docs/papers/2026/p4506r0.pdf#page=9),
[Microsoft `FlsGetValue`](https://learn.microsoft.com/en-us/windows/desktop/api/fibersapi/nf-fibersapi-flsgetvalue).

## Patch contents

[`patches/wine/0001-kernelbase-export-flsgetvalue2.patch`](../patches/wine/0001-kernelbase-export-flsgetvalue2.patch)
targets upstream Wine 11.23 commit
`6a4bd25bb98dd0a840bef4a5ee8e8f4e07f3a987`. It:

- Implements `kernelbase.FlsGetValue2` using `RtlFlsGetValue` without the
  `FlsGetValue` wrapper that resets `LastError`.
- Adds the `kernelbase` export and a `kernel32` forwarder.
- Adds the public declaration to Wine's `fibersapi.h`.

The implementation returns the slot value on success and `NULL` when the
underlying FLS read reports failure. The project does not claim that this
export caused the Roblox exit; the Player's exit stayed the same after the
export became available.

## Build and test

Apply the patch to an unmodified Wine 11.23 source checkout at the recorded
commit, using the existing x86-64 build configuration:

```sh
git apply --unidiff-zero /path/to/roblox-linux-runtime/patches/wine/0001-kernelbase-export-flsgetvalue2.patch
make dlls/kernelbase/x86_64-windows/kernelbase.dll \
     dlls/kernel32/x86_64-windows/kernel32.dll
```

Build the ordinary x64 probe in the runtime repository, then run it under
the patched Wine build. A custom x86-64-only Wine build needs an initialized
prefix; the repository's fresh-prefix comparison prefix is not suitable for
that configuration.

```sh
make windows-tests
WINE=/path/to/patched/wine \
WINEPREFIX=/path/to/initialized-prefix \
make fls-value2-test
```

The PE resolves `FlsGetValue2` from both `kernelbase.dll` and `kernel32.dll`,
reads an empty slot and a populated slot, and verifies that sentinel
`LastError` values survive the calls. It exits with Windows status `0x41`
on success. Unmodified Wine 11.23 lacks the export and exits with the test's
`0x21` missing-export code.

## Licensing and attribution

The modified implementation files remain Wine project files with their
existing copyright and LGPL 2.1-or-later notices. The patch is project-authored
and adapts Wine's existing `RtlFlsGetValue` path; no code was copied from
ReactOS, TuxBlox, Quadra, or another third-party project. Distributing the
patched Wine implementation must retain Wine's applicable LGPL notices and
source availability requirements. The PE regression probe is original
project code.

# Wine integration patch: service-notification hard errors

[`0002-ntdll-report-service-notification-hard-errors.patch`](../patches/wine/0002-ntdll-report-service-notification-hard-errors.patch)
targets the same Wine 11.23 commit. When a program calls `NtRaiseHardError`
with `STATUS_SERVICE_NOTIFICATION`, it logs the message caption and text on
the `ntdll` error channel. The call still returns `STATUS_NOT_IMPLEMENTED` and
no dialog is displayed. The 32-bit `wow64` stub is unchanged.

```sh
WINE=/path/to/patched/wine make harderror-text-test
```

The probe checks readable strings, an unreadable buffer, a null string and an
unrelated status whose parameters must not be decoded. The patch and probe are
original project code; the patched file remains LGPL 2.1-or-later.
