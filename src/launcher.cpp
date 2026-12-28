#include "compat_win32.h"
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <string>
#include <vector>
#include <unistd.h>

namespace fs = std::filesystem;
static std::string env(const char *key) {
    const char *value = std::getenv(key);
    return value ? value : "";
}
static fs::path config_path() {
    auto root = env("XDG_CONFIG_HOME");
    if (root.empty()) root = (fs::path(env("HOME")) / ".config").string();
    return fs::path(root) / "roblox-linux-runtime" / "launcher.conf";
}
static void usage() {
    std::cout << "roblox-linux-launcher [--player PATH] [--wine COMMAND] [--uri URI]\n"
                 "roblox-linux-launcher --installer PATH [--wine COMMAND]\n"
                 "roblox-linux-launcher --abi-self-test\n"
                 "Configuration: " << config_path() << "\n";
}
int main(int argc, char **argv) {
    std::string player, wine = "wine", installer, uri;
    std::ifstream config(config_path());
    std::string line;
    while (std::getline(config, line)) {
        if (!line.empty() && line.back() == '\r') line.pop_back();
        auto pos = line.find('=');
        if (pos == std::string::npos) continue;
        auto key = line.substr(0, pos), value = line.substr(pos + 1);
        if (key == "player") player = value;
        if (key == "wine" && !value.empty()) wine = value;
    }
    for (int i = 1; i < argc; ++i) {
        std::string arg = argv[i];
        if (arg == "--abi-self-test") {
            auto event = CreateEventW(nullptr, 0, 1, nullptr);
            if (!event) return 1;
            bool ok = WaitForSingleObject(event, 0) == CR_WAIT_OBJECT_0
                && WaitForSingleObject(event, 0) == CR_WAIT_TIMEOUT
                && SetEvent(event) && CloseHandle(event);
            std::cout << (ok ? "Win64 ABI event self-test passed\n" : "Win64 ABI event self-test failed\n");
            return ok ? 0 : 1;
        }
        if (arg == "--help") { usage(); return 0; }
        if (arg == "--player" || arg == "--wine" || arg == "--installer" || arg == "--uri") {
            if (++i == argc) { std::cerr << "Missing value for " << arg << "\n"; return 2; }
            if (arg == "--player") player = argv[i];
            if (arg == "--wine") wine = argv[i];
            if (arg == "--installer") installer = argv[i];
            if (arg == "--uri") uri = argv[i];
        } else if (arg.rfind("roblox:", 0) == 0 || arg.rfind("roblox-player:", 0) == 0) {
            if (!uri.empty()) { std::cerr << "Multiple URIs supplied\n"; return 2; }
            uri = arg;
        } else { std::cerr << "Unknown argument: " << arg << "\n"; return 2; }
    }
    if (!uri.empty() && uri.rfind("roblox:", 0) != 0 && uri.rfind("roblox-player:", 0) != 0) {
        std::cerr << "Expected a Roblox protocol URI\n"; return 2;
    }
    if (!installer.empty() && !uri.empty()) {
        std::cerr << "An installer cannot receive a game URI\n"; return 2;
    }
    auto target = installer.empty() ? player : installer;
    std::error_code ec;
    if (target.empty() || !fs::is_regular_file(target, ec)) {
        std::cerr << "Executable not found. Set player in " << config_path()
                  << " or pass --player PATH. Use --installer PATH for the official installer.\n";
        return 2;
    }
    std::vector<char *> args;
    args.push_back(wine.data());
    args.push_back(target.data());
    if (!uri.empty()) args.push_back(uri.data());
    args.push_back(nullptr);
    execvp(wine.c_str(), args.data());
    std::perror("Could not start the configured Wine command");
    return 127;
}
