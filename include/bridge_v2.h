#ifndef CR_BRIDGE_V2_H
#define CR_BRIDGE_V2_H
#include <stdint.h>
#define CR2_VERSION 2u
#define CR2_MAX_WAIT_MS 60000u
#define CR2_INFINITE 0xffffffffu
enum { CR2_HELLO = 0, CR2_CREATE = 1, CR2_SET, CR2_RESET, CR2_WAIT,
       CR2_CLOSE, CR2_FILETIME };
/* Little-endian x86-64 protocol. Each connection carries one request.
   HELLO keeps its connection open for the lifetime of the client. */
typedef struct {
    uint32_t version, operation;
    uint64_t session, handle, arg0, arg1;
} Cr2Request;
typedef struct {
    uint64_t result;
    uint32_t error, version;
} Cr2Reply;
#ifdef __cplusplus
static_assert(sizeof(Cr2Request) == 40 && sizeof(Cr2Reply) == 16, "protocol layout");
#else
_Static_assert(sizeof(Cr2Request) == 40 && sizeof(Cr2Reply) == 16, "protocol layout");
#endif
#endif
