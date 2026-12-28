#include "bridge_v2.h"
typedef uintptr_t SOCKET;
typedef void *HANDLE;
typedef uint32_t DWORD;
typedef int32_t BOOL;
#define IMPORT __declspec(dllimport)
#define INVALID_SOCKET_VALUE ((SOCKET)-1)
IMPORT DWORD GetEnvironmentVariableW(const uint16_t *, uint16_t *, DWORD);
IMPORT BOOL InitOnceExecuteOnce(void **, BOOL (*)(void *, void *, void **), void *, void **);
IMPORT void SetLastError(DWORD);
IMPORT int WSAStartup(uint16_t, void *);
IMPORT SOCKET socket(int, int, int);
IMPORT int connect(SOCKET, const void *, int);
IMPORT int send(SOCKET, const char *, int, int);
IMPORT int recv(SOCKET, char *, int, int);
IMPORT int setsockopt(SOCKET, int, int, const char *, int);
IMPORT int closesocket(SOCKET);

struct Address { uint16_t family, port; uint32_t address; char zero[8]; };
static void *once;
static SOCKET control = INVALID_SOCKET_VALUE;
static uint64_t session_id;
static uint16_t port_number;
static const uint16_t port_env[] = {'C','R','_','B','R','I','D','G','E','_','P','O','R','T',0};

static int transfer(SOCKET s, void *data, int count, int writing) {
    char *p = (char *)data;
    while (count > 0) {
        int n = writing ? send(s, p, count, 0) : recv(s, p, count, 0);
        if (n <= 0) return 0;
        p += n; count -= n;
    }
    return 1;
}
static SOCKET open_channel(DWORD timeout) {
    SOCKET s = socket(2, 1, 6);
    if (s == INVALID_SOCKET_VALUE) return s;
    DWORD send_timeout = 5000;
    setsockopt(s, 0xffff, 0x1005, (const char *)&send_timeout, sizeof(send_timeout));
    setsockopt(s, 0xffff, 0x1006, (const char *)&timeout, sizeof(timeout));
    struct Address addr = {2, (uint16_t)((port_number << 8) | (port_number >> 8)),
                           0x0100007f, {0}};
    if (connect(s, &addr, sizeof(addr))) { closesocket(s); return INVALID_SOCKET_VALUE; }
    return s;
}
static BOOL initialize(void *a, void *b, void **c) {
    (void)a; (void)b; (void)c;
    uint16_t text[8];
    DWORD n = GetEnvironmentVariableW(port_env, text, 8);
    if (!n || n >= 8) return 0;
    uint32_t port = 0;
    for (DWORD i = 0; i < n; ++i) {
        if (text[i] < '0' || text[i] > '9') return 0;
        port = port * 10 + text[i] - '0';
        if (port > 65535) return 0;
    }
    if (!port) return 0;
    uint64_t wsa_data[64];
    if (WSAStartup(0x0202, wsa_data)) return 0;
    port_number = (uint16_t)port;
    SOCKET s = open_channel(5000);
    if (s == INVALID_SOCKET_VALUE) return 0;
    Cr2Request q = {CR2_VERSION, CR2_HELLO, 0, 0, 0, 0};
    Cr2Reply r;
    if (!transfer(s, &q, sizeof(q), 1) || !transfer(s, &r, sizeof(r), 0) ||
        r.version != CR2_VERSION || r.error || !r.result) {
        closesocket(s); return 0;
    }
    control = s; session_id = r.result;
    // The control socket is kept open until process exit.
    return 1;
}
static Cr2Reply request(uint32_t op, uint64_t h, uint64_t a, uint64_t b, DWORD timeout) {
    Cr2Reply fail = {UINT64_MAX, 1722, CR2_VERSION};
    if (!InitOnceExecuteOnce(&once, initialize, 0, 0)) { SetLastError(fail.error); return fail; }
    SOCKET s = open_channel(timeout);
    if (s == INVALID_SOCKET_VALUE) { SetLastError(fail.error); return fail; }
    Cr2Request q = {CR2_VERSION, op, session_id, h, a, b};
    Cr2Reply r;
    int ok = transfer(s, &q, sizeof(q), 1) && transfer(s, &r, sizeof(r), 0);
    closesocket(s);
    if (!ok || r.version != CR2_VERSION) { SetLastError(fail.error); return fail; }
    if (r.error) SetLastError(r.error);
    return r;
}
void *v2_CreateEventW(void *attributes, int32_t manual, int32_t initial, const uint16_t *name) {
    if (attributes || name) { SetLastError(87); return 0; }
    Cr2Reply r = request(CR2_CREATE, 0, manual != 0, initial != 0, 5000);
    return r.error ? 0 : (void *)(uintptr_t)r.result;
}
int32_t v2_SetEvent(void *h) { Cr2Reply r = request(CR2_SET, (uintptr_t)h, 0, 0, 5000); return !r.error && r.result == 1; }
int32_t v2_ResetEvent(void *h) { Cr2Reply r = request(CR2_RESET, (uintptr_t)h, 0, 0, 5000); return !r.error && r.result == 1; }
int32_t v2_CloseHandle(void *h) { Cr2Reply r = request(CR2_CLOSE, (uintptr_t)h, 0, 0, 5000); return !r.error && r.result == 1; }
uint32_t v2_WaitForSingleObject(void *h, uint32_t ms) {
    if (ms > CR2_MAX_WAIT_MS && ms != CR2_INFINITE) { SetLastError(87); return 0xffffffffu; }
    Cr2Reply r = request(CR2_WAIT, (uintptr_t)h, ms, 0,
                         ms == CR2_INFINITE ? 0 : ms + 5000);
    return r.error ? 0xffffffffu : (uint32_t)r.result;
}
void v2_GetSystemTimeAsFileTime(uint32_t *out) {
    if (!out) { SetLastError(87); return; }
    Cr2Reply r = request(CR2_FILETIME, 0, 0, 0, 5000);
    uint64_t t = r.error ? 0 : r.result;
    out[0] = (uint32_t)t; out[1] = (uint32_t)(t >> 32);
}
