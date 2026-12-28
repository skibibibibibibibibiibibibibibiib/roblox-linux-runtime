#ifndef COMPAT_WIN32_H
#define COMPAT_WIN32_H
#include <stdint.h>
#if defined(_WIN32)
#define CR_WINAPI
#ifdef CR_WIN_IMPORT
#define CR_WIN_API __declspec(dllimport)
#else
#define CR_WIN_API
#endif
#elif defined(__x86_64__)
#define CR_WINAPI __attribute__((ms_abi))
#define CR_WIN_API
#else
#error "The Win32 compatibility module currently requires x86-64"
#endif
#ifdef __cplusplus
extern "C" {
#endif
typedef void *CR_HANDLE;
typedef uint32_t CR_DWORD;
typedef int32_t CR_BOOL;
#define CR_WAIT_OBJECT_0 0u
#define CR_WAIT_TIMEOUT 258u
#define CR_WAIT_FAILED 0xffffffffu
#define CR_INFINITE 0xffffffffu
CR_WIN_API CR_HANDLE CR_WINAPI CreateEventW(void *attributes, CR_BOOL manual_reset,
                                            CR_BOOL initial_state, const uint16_t *name);
CR_WIN_API CR_BOOL CR_WINAPI SetEvent(CR_HANDLE handle);
CR_WIN_API CR_BOOL CR_WINAPI ResetEvent(CR_HANDLE handle);
CR_WIN_API CR_DWORD CR_WINAPI WaitForSingleObject(CR_HANDLE handle, CR_DWORD milliseconds);
CR_WIN_API CR_BOOL CR_WINAPI CloseHandle(CR_HANDLE handle);
CR_WIN_API CR_DWORD CR_WINAPI GetLastError(void);
CR_WIN_API void CR_WINAPI SetLastError(CR_DWORD error);
#ifdef __cplusplus
}
#endif
#endif
