#pragma once
#include "bridge_v2.h"
#include <cstdint>
#include <functional>
#include <memory>
#include <mutex>
#include <unordered_map>
#include <unordered_set>

struct Session {
    std::mutex mutex;
    bool closed = false;
    std::unordered_set<uintptr_t> handles;
};
using Handler = std::function<Cr2Reply(Session &, const Cr2Request &, int)>;
using Registry = std::unordered_map<uint32_t, Handler>;
void register_sync(Registry &registry);
void register_time(Registry &registry);
void close_session(Session &session);
