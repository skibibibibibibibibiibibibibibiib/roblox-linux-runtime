#include "dispatch.h"
#include "compat_runtime.h"
void register_time(Registry &r) {
    r[CR2_FILETIME] = [](Session &, const Cr2Request &q, int) -> Cr2Reply {
        if (q.handle || q.arg0 || q.arg1) return {0, 87, CR2_VERSION};
        return {cr_filetime(), 0, CR2_VERSION};
    };
}
