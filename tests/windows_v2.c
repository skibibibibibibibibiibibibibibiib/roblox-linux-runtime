#define CR_WIN_IMPORT
#include "compat_win32.h"
#define IMPORT __declspec(dllimport)
IMPORT void GetSystemTimeAsFileTime(uint32_t *);
IMPORT void ExitProcess(uint32_t);
IMPORT void *CreateThread(void *, uintptr_t, uint32_t (*)(void *), void *, uint32_t, uint32_t *);
IMPORT uint32_t WaitForMultipleObjects(uint32_t, const void *const *, int32_t, uint32_t);
IMPORT int32_t QueryPerformanceCounter(int64_t *);
IMPORT int32_t QueryPerformanceFrequency(int64_t *);
IMPORT void *GetStdHandle(uint32_t);
IMPORT int32_t WriteFile(void *, const void *, uint32_t, uint32_t *, void *);
static void report_benchmark(void) {
    int64_t start, end, frequency;
    uint32_t ft[2], written;
    if (!QueryPerformanceFrequency(&frequency) || !QueryPerformanceCounter(&start)) return;
    for (int i = 0; i < 100; ++i) GetSystemTimeAsFileTime(ft);
    if (!QueryPerformanceCounter(&end) || frequency <= 0) return;
    uint64_t us = (uint64_t)(end - start) * 1000000ULL / (uint64_t)frequency;
    char line[64] = "100 bridged FILETIME calls: ";
    uint32_t pos = 28;
    char digits[24]; int n = 0;
    do { digits[n++] = '0' + us % 10; us /= 10; } while (us);
    while (n) line[pos++] = digits[--n];
    line[pos++] = ' '; line[pos++] = 'u'; line[pos++] = 's'; line[pos++] = '\n';
    WriteFile(GetStdHandle((uint32_t)-11), line, pos, &written, 0);
}
static CR_HANDLE event;
static uint32_t signal_thread(void *unused) {
    (void)unused;
    return SetEvent(event) ? 0 : 1;
}
void entry(void) {
    uint32_t a[2], b[2];
    GetSystemTimeAsFileTime(a);
    if (!a[0] && !a[1]) ExitProcess(10);
    event = CreateEventW(0, 0, 0, 0);
    if (!event) ExitProcess(11);
    if (WaitForSingleObject(event, 0) != CR_WAIT_TIMEOUT) ExitProcess(12);
    if (WaitForSingleObject(event, 25) != CR_WAIT_TIMEOUT) ExitProcess(23);
    if (WaitForSingleObject(event, 60001) != CR_WAIT_FAILED || GetLastError() != 87) ExitProcess(24);
    void *thread = CreateThread(0, 0, signal_thread, 0, 0, 0);
    if (!thread) ExitProcess(13);
    if (WaitForSingleObject(event, 5000) != CR_WAIT_OBJECT_0) ExitProcess(14);
    if (WaitForMultipleObjects(1, (const void *const *)&thread, 1, 5000) != 0) ExitProcess(15);
    if (!ResetEvent(event) || !CloseHandle(event)) ExitProcess(16);
    if (SetEvent(event) || GetLastError() != 6) ExitProcess(17);
    /* Deliberately leave one event open to exercise session cleanup. */
    if (!CreateEventW(0, 1, 0, 0)) ExitProcess(18);
    GetSystemTimeAsFileTime(b);
    uint64_t first = ((uint64_t)a[1] << 32) | a[0];
    uint64_t last = ((uint64_t)b[1] << 32) | b[0];
    if (last < first || last - first > 600000000ULL) ExitProcess(19);
    report_benchmark();
    ExitProcess(0);
}
