#include "dispatch.h"
#include "compat_win32.h"
#include <algorithm>
#include <chrono>
#include <cstdio>
#include <poll.h>

static Cr2Reply reply(uint64_t result, uint32_t error = 0) {
    return {result, error, CR2_VERSION};
}
void close_session(Session &s) {
    std::lock_guard<std::mutex> lock(s.mutex);
    s.closed = true;
    std::printf("session-cleanup released=%zu\n", s.handles.size()); std::fflush(stdout);
    for (auto h : s.handles) CloseHandle(reinterpret_cast<void *>(h));
    s.handles.clear();
}
void register_sync(Registry &r) {
    r[CR2_CREATE] = [](Session &s, const Cr2Request &q, int) {
        if (q.arg0 > 1 || q.arg1 > 1 || q.handle) return reply(0, 87);
        std::lock_guard<std::mutex> lock(s.mutex);
        if (s.closed) return reply(0, 6);
        SetLastError(0);
        auto h = CreateEventW(nullptr, q.arg0, q.arg1, nullptr);
        if (!h) return reply(0, GetLastError());
        s.handles.insert(reinterpret_cast<uintptr_t>(h));
        return reply(reinterpret_cast<uintptr_t>(h));
    };
    for (auto op : {CR2_SET, CR2_RESET, CR2_CLOSE}) {
        r[op] = [op](Session &s, const Cr2Request &q, int) {
            if (q.arg0 || q.arg1) return reply(0, 87);
            std::lock_guard<std::mutex> lock(s.mutex);
            auto it = s.handles.find(q.handle);
            if (s.closed || it == s.handles.end()) return reply(0, 6);
            auto h = reinterpret_cast<void *>(q.handle);
            if (op == CR2_CLOSE) {
                CloseHandle(h); s.handles.erase(it); return reply(1);
            }
            return reply(op == CR2_SET ? SetEvent(h) : ResetEvent(h));
        };
    }
    r[CR2_WAIT] = [](Session &s, const Cr2Request &q, int fd) {
        if (q.arg1 || (q.arg0 > CR2_MAX_WAIT_MS && q.arg0 != CR2_INFINITE))
            return reply(CR_WAIT_FAILED, 87);
        auto start = std::chrono::steady_clock::now();
        for (;;) {
            {
                std::lock_guard<std::mutex> lock(s.mutex);
                if (s.closed || !s.handles.count(q.handle)) return reply(CR_WAIT_FAILED, 6);
                // Zero-time wait under the session lock keeps closing a handle
                // from racing with the actual operation.
                auto result = WaitForSingleObject(reinterpret_cast<void *>(q.handle), 0);
                if (result != CR_WAIT_TIMEOUT) return reply(result);
            }
            if (!q.arg0) return reply(CR_WAIT_TIMEOUT);
            auto elapsed = std::chrono::duration_cast<std::chrono::milliseconds>(
                std::chrono::steady_clock::now() - start).count();
            if (q.arg0 != CR2_INFINITE && static_cast<uint64_t>(elapsed) >= q.arg0)
                return reply(CR_WAIT_TIMEOUT);
            // The Linux event wait is bounded so disconnects can cancel it.
            // Never hold the session lock while waiting.
            auto slice = q.arg0 == CR2_INFINITE ? 250u :
                static_cast<uint32_t>(std::min<int64_t>(250, q.arg0 - elapsed));
            auto result = WaitForSingleObject(reinterpret_cast<void *>(q.handle), slice);
            if (result != CR_WAIT_TIMEOUT) return reply(result, result == CR_WAIT_FAILED ? 6 : 0);
            pollfd p{fd, POLLIN | POLLRDHUP, 0};
            if (poll(&p, 1, 0) > 0) return reply(CR_WAIT_FAILED, 6);
        }
    };
}
