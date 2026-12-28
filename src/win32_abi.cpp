#include "compat_win32.h"
// Keep the Windows ABI boundary in its own translation unit. The implementation
// uses the host ABI, including for thread-local storage and C++ library calls.
extern "C" {
CR_HANDLE cr_impl_CreateEventW(void *, CR_BOOL, CR_BOOL, const uint16_t *);
CR_BOOL cr_impl_SetEvent(CR_HANDLE);
CR_BOOL cr_impl_ResetEvent(CR_HANDLE);
CR_DWORD cr_impl_WaitForSingleObject(CR_HANDLE, CR_DWORD);
CR_BOOL cr_impl_CloseHandle(CR_HANDLE);
CR_DWORD cr_impl_GetLastError(void);
void cr_impl_SetLastError(CR_DWORD);

CR_HANDLE CR_WINAPI CreateEventW(void *a, CR_BOOL m, CR_BOOL i, const uint16_t *n) {
    return cr_impl_CreateEventW(a, m, i, n);
}
CR_BOOL CR_WINAPI SetEvent(CR_HANDLE h) { return cr_impl_SetEvent(h); }
CR_BOOL CR_WINAPI ResetEvent(CR_HANDLE h) { return cr_impl_ResetEvent(h); }
CR_DWORD CR_WINAPI WaitForSingleObject(CR_HANDLE h, CR_DWORD ms) {
    return cr_impl_WaitForSingleObject(h, ms);
}
CR_BOOL CR_WINAPI CloseHandle(CR_HANDLE h) { return cr_impl_CloseHandle(h); }
CR_DWORD CR_WINAPI GetLastError(void) { return cr_impl_GetLastError(); }
void CR_WINAPI SetLastError(CR_DWORD e) { cr_impl_SetLastError(e); }
}
