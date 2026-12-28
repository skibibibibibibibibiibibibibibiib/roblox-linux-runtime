/* Keep bridge exports separate from kernel32 handles used by the GUI. */
#include <stdint.h>
#define IMPORT __declspec(dllimport)
IMPORT void *LoadLibraryW(const uint16_t *);
IMPORT void *GetProcAddress(void *, const char *);
typedef void *(*create_event)(void *, int32_t, int32_t, const uint16_t *);
typedef uint32_t (*wait_event)(void *, uint32_t);
typedef int32_t (*close_event)(void *);
int bridge_probe(void) {
    static const uint16_t name[] = {'c','o','m','p','a','t','w','i','n','.','d','l','l',0};
    /* Keep the DLL loaded for the lifetime of the bridge control connection. */
    void *module = LoadLibraryW(name);
    if (!module) return 0;
    create_event create = (create_event)GetProcAddress(module, "CreateEventW");
    wait_event wait = (wait_event)GetProcAddress(module, "WaitForSingleObject");
    close_event close = (close_event)GetProcAddress(module, "CloseHandle");
    if (!create || !wait || !close) return 0;
    void *event = create(0, 0, 1, 0);
    if (!event) return 0;
    int ok = wait(event, 0) == 0;
    return close(event) && ok;
}
