#ifndef CR_BRIDGE_PROTOCOL_H
#define CR_BRIDGE_PROTOCOL_H
#include <stdint.h>
#define CR_BRIDGE_MAGIC 0x43524231u
#define CR_BRIDGE_SLOTS 16
enum { CR_FREE, CR_CLAIMED, CR_REQUEST, CR_BUSY, CR_DONE };
enum { CR_CREATE = 1, CR_SET, CR_RESET, CR_WAIT, CR_CLOSE };
/* Fixed-width shared layout. State is accessed with atomic operations. */
typedef struct {
    uint32_t state, operation;
    uint64_t handle, arg0, arg1, arg2, result;
    uint32_t error, reserved;
    uint64_t padding;
} CrBridgeSlot;
typedef struct {
    uint32_t magic, slots;
    uint64_t reserved[7];
    CrBridgeSlot slot[CR_BRIDGE_SLOTS];
} CrBridge;
#ifdef __cplusplus
static_assert(sizeof(CrBridgeSlot) == 64 && sizeof(CrBridge) == 1088, "bridge layout");
#else
_Static_assert(sizeof(CrBridgeSlot) == 64 && sizeof(CrBridge) == 1088, "bridge layout");
#endif
#endif
