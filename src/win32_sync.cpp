#include "compat_win32.h"
#include <chrono>
#include <condition_variable>
#include <cstdint>
#include <memory>
#include <mutex>
#include <unordered_map>

namespace {
constexpr CR_DWORD invalid_handle = 6, invalid_parameter = 87, out_of_memory = 8;
struct Event {
    bool manual, signaled, closed = false;
    std::condition_variable changed;
    Event(bool m, bool s) : manual(m), signaled(s) {}
};
std::mutex mutex;
std::unordered_map<uintptr_t, std::shared_ptr<Event>> events;
uintptr_t next_handle = 1;
thread_local CR_DWORD last_error = 0;
// Called with mutex held. Handles are opaque IDs and are never dereferenced.
std::shared_ptr<Event> find_event(CR_HANDLE handle) {
    auto it = events.find(reinterpret_cast<uintptr_t>(handle));
    if (it == events.end()) { last_error = invalid_handle; return {}; }
    return it->second;
}
}

extern "C" CR_HANDLE cr_impl_CreateEventW(void *attributes, CR_BOOL manual,
                                              CR_BOOL initial, const uint16_t *name) {
    // Named events and custom security attributes are not implemented.
    if (attributes || name) { last_error = invalid_parameter; return nullptr; }
    try {
        auto event = std::make_shared<Event>(manual != 0, initial != 0);
        std::lock_guard<std::mutex> lock(mutex);
        if (!next_handle) { last_error = out_of_memory; return nullptr; }
        uintptr_t id = next_handle++;
        events.emplace(id, std::move(event));
        return reinterpret_cast<CR_HANDLE>(id);
    } catch (const std::bad_alloc &) { last_error = out_of_memory; return nullptr; }
}
extern "C" CR_BOOL cr_impl_SetEvent(CR_HANDLE handle) {
    std::lock_guard<std::mutex> lock(mutex);
    auto event = find_event(handle);
    if (!event) return 0;
    event->signaled = true;
    if (event->manual) event->changed.notify_all();
    else event->changed.notify_one();
    return 1;
}
extern "C" CR_BOOL cr_impl_ResetEvent(CR_HANDLE handle) {
    std::lock_guard<std::mutex> lock(mutex);
    auto event = find_event(handle);
    if (!event) return 0;
    event->signaled = false;
    return 1;
}
extern "C" CR_DWORD cr_impl_WaitForSingleObject(CR_HANDLE handle, CR_DWORD ms) {
    std::unique_lock<std::mutex> lock(mutex);
    auto event = find_event(handle);
    if (!event) return CR_WAIT_FAILED;
    auto ready = [&] { return event->signaled || event->closed; };
    if (ms == CR_INFINITE) event->changed.wait(lock, ready);
    else if (!event->changed.wait_for(lock, std::chrono::milliseconds(ms), ready))
        return CR_WAIT_TIMEOUT;
    if (event->closed) { last_error = invalid_handle; return CR_WAIT_FAILED; }
    if (!event->manual) event->signaled = false;
    return CR_WAIT_OBJECT_0;
}
extern "C" CR_BOOL cr_impl_CloseHandle(CR_HANDLE handle) {
    std::lock_guard<std::mutex> lock(mutex);
    auto event = find_event(handle);
    if (!event) return 0;
    events.erase(reinterpret_cast<uintptr_t>(handle));
    event->closed = true;
    event->changed.notify_all();
    return 1;
}
extern "C" CR_DWORD cr_impl_GetLastError(void) { return last_error; }
extern "C" void cr_impl_SetLastError(CR_DWORD error) { last_error = error; }
