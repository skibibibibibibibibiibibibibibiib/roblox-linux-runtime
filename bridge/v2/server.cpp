#include "dispatch.h"
#include <arpa/inet.h>
#include <atomic>
#include <cerrno>
#include <condition_variable>
#include <csignal>
#include <cstdio>
#include <cstring>
#include <memory>
#include <netinet/in.h>
#include <poll.h>
#include <sys/socket.h>
#include <thread>
#include <unistd.h>

namespace {
volatile sig_atomic_t stopping = 0;
void stop(int) { stopping = 1; }
std::mutex sessions_mutex, workers_mutex;
std::condition_variable workers_done;
struct Client { std::shared_ptr<Session> session; int control; };
std::unordered_map<uint64_t, Client> sessions;
uint64_t next_session = 1;
unsigned workers = 0;
Registry registry;

bool receive(int fd, void *data, size_t size, int timeout) {
    auto p = static_cast<char *>(data);
    while (size) {
        pollfd poller{fd, POLLIN, 0};
        int r;
        do { r = poll(&poller, 1, timeout); } while (r < 0 && errno == EINTR && !stopping);
        if (r <= 0) return false;
        ssize_t n = recv(fd, p, size, 0);
        if (n <= 0) return false;
        p += n; size -= n;
    }
    return true;
}
bool send_reply(int fd, const Cr2Reply &reply) {
    const char *p = reinterpret_cast<const char *>(&reply);
    size_t left = sizeof(reply);
    while (left) {
        auto n = send(fd, p, left, MSG_NOSIGNAL);
        if (n <= 0) return false;
        p += n; left -= n;
    }
    return true;
}
void serve(int fd) {
    Cr2Request q{};
    if (!receive(fd, &q, sizeof(q), 5000) || q.version != CR2_VERSION) {
        send_reply(fd, {0, 87, CR2_VERSION}); return;
    }
    if (q.operation == CR2_HELLO) {
        if (q.session || q.handle || q.arg0 || q.arg1) {
            send_reply(fd, {0, 87, CR2_VERSION}); return;
        }
        auto session = std::make_shared<Session>();
        uint64_t id;
        {
            std::lock_guard<std::mutex> lock(sessions_mutex);
            if (stopping) return;
            id = next_session++;
            sessions.emplace(id, Client{session, fd});
        }
        std::printf("session-open %llu\n", (unsigned long long)id); std::fflush(stdout);
        if (send_reply(fd, {id, 0, CR2_VERSION})) {
            // A control connection stays open until the client exits.
            char byte;
            while (recv(fd, &byte, 1, 0) < 0 && errno == EINTR && !stopping) {}
        }
        {
            std::lock_guard<std::mutex> lock(sessions_mutex);
            sessions.erase(id);
        }
        close_session(*session);
        std::printf("session-close %llu\n", (unsigned long long)id); std::fflush(stdout);
        return;
    }
    std::shared_ptr<Session> session;
    {
        std::lock_guard<std::mutex> lock(sessions_mutex);
        auto it = sessions.find(q.session);
        if (it != sessions.end()) session = it->second.session;
    }
    Cr2Reply result{0, 6, CR2_VERSION};
    auto handler = registry.find(q.operation);
    if (session && handler != registry.end()) result = handler->second(*session, q, fd);
    else if (session) result.error = 87;
    std::printf("call session=%llu op=%u error=%u\n",
                (unsigned long long)q.session, q.operation, result.error);
    std::fflush(stdout);
    send_reply(fd, result);
}
void worker(int fd) {
    serve(fd);
    close(fd);
    std::lock_guard<std::mutex> lock(workers_mutex);
    --workers; workers_done.notify_all();
}
}
int main() {
    struct sigaction action{};
    action.sa_handler = stop;
    sigemptyset(&action.sa_mask);
    sigaction(SIGTERM, &action, nullptr);
    sigaction(SIGINT, &action, nullptr);
    register_sync(registry); register_time(registry);
    int listener = socket(AF_INET, SOCK_STREAM, 0);
    if (listener < 0) { std::perror("socket"); return 1; }
    sockaddr_in addr{};
    addr.sin_family = AF_INET;
    addr.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    if (bind(listener, reinterpret_cast<sockaddr *>(&addr), sizeof(addr)) ||
        listen(listener, 64)) { std::perror("listen"); close(listener); return 1; }
    socklen_t len = sizeof(addr);
    getsockname(listener, reinterpret_cast<sockaddr *>(&addr), &len);
    std::printf("ready port=%u\n", ntohs(addr.sin_port)); std::fflush(stdout);
    while (!stopping) {
        pollfd p{listener, POLLIN, 0};
        int r = poll(&p, 1, -1);
        if (r < 0 && errno == EINTR) continue;
        if (r <= 0) break;
        int fd = accept(listener, nullptr, nullptr);
        if (fd < 0) continue;
        {
            std::lock_guard<std::mutex> lock(workers_mutex);
            if (workers >= 128) { close(fd); continue; }
            ++workers;
        }
        try { std::thread(worker, fd).detach(); }
        catch (...) {
            close(fd);
            std::lock_guard<std::mutex> lock(workers_mutex);
            --workers;
        }
    }
    close(listener);
    {
        std::lock_guard<std::mutex> lock(sessions_mutex);
        for (auto &entry : sessions) shutdown(entry.second.control, SHUT_RDWR);
    }
    std::unique_lock<std::mutex> lock(workers_mutex);
    workers_done.wait(lock, [] { return workers == 0; });
}
