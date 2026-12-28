#define CR_WIN_IMPORT
#include "compat_win32.h"
#define IMPORT __declspec(dllimport)
IMPORT void ExitProcess(uint32_t);
IMPORT void *GetCurrentProcess(void);
IMPORT int32_t TerminateProcess(void *, uint32_t);
IMPORT void *CreateThread(void *, uintptr_t, uint32_t (*)(void *), void *, uint32_t, uint32_t *);
IMPORT void Sleep(uint32_t);
static CR_HANDLE event;
static uint32_t wait_thread(void *unused) {
    (void)unused;
    return WaitForSingleObject(event, CR_INFINITE);
}
void entry(void) {
    event = CreateEventW(0, 1, 0, 0);
    if (!event) ExitProcess(20);
    if (!CreateThread(0, 0, wait_thread, 0, 0, 0)) ExitProcess(21);
    Sleep(200);
    /* Simulate abrupt process loss while a request is pending. */
    TerminateProcess(GetCurrentProcess(), 42);
    ExitProcess(22);
}
