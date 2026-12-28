#include "bridge_protocol.h"
typedef void *HANDLE;
typedef uint32_t DWORD;
typedef int32_t BOOL;
#define IMPORT __declspec(dllimport)
IMPORT DWORD GetEnvironmentVariableW(const uint16_t *, uint16_t *, DWORD);
IMPORT HANDLE CreateFileW(const uint16_t *, DWORD, DWORD, void *, DWORD, DWORD, HANDLE);
IMPORT HANDLE CreateFileMappingW(HANDLE, void *, DWORD, DWORD, DWORD, const uint16_t *);
IMPORT void *MapViewOfFile(HANDLE, DWORD, DWORD, DWORD, uintptr_t);
IMPORT BOOL UnmapViewOfFile(const void *);
IMPORT BOOL CloseHandle(HANDLE);
IMPORT void Sleep(DWORD);
IMPORT void SetLastError(DWORD);
static const uint16_t env_name[] = {'C','R','_','B','R','I','D','G','E','_','F','I','L','E',0};
static uint64_t call_bridge(DWORD op, uint64_t handle, uint64_t a, uint64_t b, uint64_t c) {
    uint16_t path[1024];
    DWORD n = GetEnvironmentVariableW(env_name, path, 1024);
    if (!n || n >= 1024) { SetLastError(87); return UINT64_MAX; }
    HANDLE file = CreateFileW(path, 0xc0000000u, 3, 0, 3, 0x80, 0);
    if (file == (HANDLE)(uintptr_t)-1) return UINT64_MAX;
    HANDLE mapping = CreateFileMappingW(file, 0, 4, 0, 0, 0);
    if (!mapping) { CloseHandle(file); SetLastError(1114); return UINT64_MAX; }
    CrBridge *bridge = (CrBridge *)MapViewOfFile(mapping, 2, 0, 0, sizeof(CrBridge));
    if (!bridge) { CloseHandle(mapping); CloseHandle(file); SetLastError(1114); return UINT64_MAX; }
    if (__atomic_load_n(&bridge->magic, __ATOMIC_ACQUIRE) != CR_BRIDGE_MAGIC ||
        bridge->slots != CR_BRIDGE_SLOTS) {
        UnmapViewOfFile(bridge); CloseHandle(mapping); CloseHandle(file);
        SetLastError(1114); return UINT64_MAX;
    }
    CrBridgeSlot *slot = 0;
    while (!slot) {
        for (int i = 0; i < CR_BRIDGE_SLOTS; ++i) {
            uint32_t expected = CR_FREE;
            if (__atomic_compare_exchange_n(&bridge->slot[i].state, &expected, CR_CLAIMED,
                                             0, __ATOMIC_ACQUIRE, __ATOMIC_RELAXED)) {
                slot = &bridge->slot[i]; break;
            }
        }
        if (!slot) Sleep(1);
    }
    slot->operation = op; slot->handle = handle;
    slot->arg0 = a; slot->arg1 = b; slot->arg2 = c;
    __atomic_store_n(&slot->state, CR_REQUEST, __ATOMIC_RELEASE);
    while (__atomic_load_n(&slot->state, __ATOMIC_ACQUIRE) != CR_DONE) Sleep(1);
    uint64_t result = slot->result;
    DWORD error = slot->error;
    __atomic_store_n(&slot->state, CR_FREE, __ATOMIC_RELEASE);
    UnmapViewOfFile(bridge); CloseHandle(mapping); CloseHandle(file);
    if (error) SetLastError(error);
    return result;
}
void *bridge_CreateEventW(void *attributes, int32_t manual, int32_t initial, const uint16_t *name) {
    if (attributes || name) { SetLastError(87); return 0; }
    uint64_t r = call_bridge(CR_CREATE, 0, manual != 0, initial != 0, 0);
    return r == UINT64_MAX ? 0 : (void *)(uintptr_t)r;
}
int32_t bridge_SetEvent(void *h) { return call_bridge(CR_SET, (uintptr_t)h, 0, 0, 0) == 1; }
int32_t bridge_ResetEvent(void *h) { return call_bridge(CR_RESET, (uintptr_t)h, 0, 0, 0) == 1; }
uint32_t bridge_WaitForSingleObject(void *h, uint32_t ms) {
    return (uint32_t)call_bridge(CR_WAIT, (uintptr_t)h, ms, 0, 0);
}
int32_t bridge_CloseHandle(void *h) { return call_bridge(CR_CLOSE, (uintptr_t)h, 0, 0, 0) == 1; }
