#define COBJMACROS
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <d3d11.h>
#include <dxgi.h>

extern int bridge_probe(void);
int _fltused = 0;
static ID3D11Device *device;
static ID3D11DeviceContext *context;
static IDXGISwapChain *chain;
static ID3D11RenderTargetView *target;
static HWND window;
static UINT width, height, pending_width, pending_height;
static unsigned frames, resizes, focus, keys, clicks, pixels, closed, bridge_ok;
static unsigned long long frame_us;
static HRESULT failure;
static int testing, extended, extended_error;
static unsigned focus_lost, fullscreen_changes, secondary_frames, secondary_created;
static unsigned long long max_frame_us;
static unsigned frame_bins[1001];
static const GUID texture_iid = {0x6f15aaf2,0xd208,0x4e89,{0x9a,0xb4,0x48,0x95,0x35,0xd3,0x4f,0x9c}};

static LRESULT CALLBACK window_proc(HWND hwnd, UINT msg, WPARAM w, LPARAM l) {
    switch (msg) {
    case WM_SIZE:
        if ((!window || hwnd == window) && w != SIZE_MINIMIZED) {
            pending_width = LOWORD(l); pending_height = HIWORD(l);
        }
        return 0;
    case WM_SETFOCUS: ++focus; return 0;
    case WM_KILLFOCUS: ++focus_lost; return 0;
    case WM_KEYDOWN: if (w == 'A') ++keys; return 0;
    case WM_LBUTTONDOWN: ++clicks; return 0;
    case WM_CLOSE:
        if (hwnd == window) { ++closed; PostQuitMessage(0); }
        else ShowWindow(hwnd, SW_HIDE);
        return 0;
    case WM_DESTROY: if (hwnd == window) PostQuitMessage(0); return 0;
    default: return DefWindowProcW(hwnd, msg, w, l);
    }
}
static HRESULT make_target(void) {
    ID3D11Texture2D *buffer = 0;
    HRESULT hr = IDXGISwapChain_GetBuffer(chain, 0, &texture_iid, (void **)&buffer);
    if (FAILED(hr)) return hr;
    hr = ID3D11Device_CreateRenderTargetView(device, (ID3D11Resource *)buffer, 0, &target);
    ID3D11Texture2D_Release(buffer);
    return hr;
}
static HRESULT check_pixel(void) {
    ID3D11Texture2D *buffer = 0, *staging = 0;
    D3D11_TEXTURE2D_DESC desc;
    D3D11_MAPPED_SUBRESOURCE map;
    HRESULT hr = IDXGISwapChain_GetBuffer(chain, 0, &texture_iid, (void **)&buffer);
    if (FAILED(hr)) return hr;
    ID3D11Texture2D_GetDesc(buffer, &desc);
    desc.Usage = D3D11_USAGE_STAGING;
    desc.BindFlags = 0; desc.CPUAccessFlags = D3D11_CPU_ACCESS_READ; desc.MiscFlags = 0;
    hr = ID3D11Device_CreateTexture2D(device, &desc, 0, &staging);
    if (SUCCEEDED(hr)) {
        ID3D11DeviceContext_CopyResource(context, (ID3D11Resource *)staging, (ID3D11Resource *)buffer);
        hr = ID3D11DeviceContext_Map(context, (ID3D11Resource *)staging, 0, D3D11_MAP_READ, 0, &map);
        if (SUCCEEDED(hr)) {
            const unsigned char *p = (const unsigned char *)map.pData;
            if (p[0] >= 24 && p[0] <= 28 && p[1] >= 100 && p[1] <= 104 &&
                p[2] >= 202 && p[2] <= 206 && p[3] == 255) ++pixels;
            else hr = E_FAIL;
            ID3D11DeviceContext_Unmap(context, (ID3D11Resource *)staging, 0);
        }
        ID3D11Texture2D_Release(staging);
    }
    ID3D11Texture2D_Release(buffer);
    return hr;
}
static HRESULT initialize_graphics(void) {
    DXGI_SWAP_CHAIN_DESC desc = {0};
    D3D_FEATURE_LEVEL level;
    desc.BufferCount = 2;
    desc.BufferDesc.Format = DXGI_FORMAT_R8G8B8A8_UNORM;
    desc.BufferUsage = DXGI_USAGE_RENDER_TARGET_OUTPUT;
    desc.OutputWindow = window;
    desc.SampleDesc.Count = 1;
    desc.Windowed = TRUE;
    desc.SwapEffect = DXGI_SWAP_EFFECT_DISCARD;
    HRESULT hr = D3D11CreateDeviceAndSwapChain(0, D3D_DRIVER_TYPE_HARDWARE, 0, 0, 0, 0,
        D3D11_SDK_VERSION, &desc, &chain, &device, &level, &context);
    if (FAILED(hr)) return hr;
    return make_target();
}
static HRESULT draw(void) {
    if (pending_width && pending_height &&
        (pending_width != width || pending_height != height)) {
        width = pending_width; height = pending_height;
        if (target) { ID3D11RenderTargetView_Release(target); target = 0; }
        HRESULT hr = IDXGISwapChain_ResizeBuffers(chain, 0, width, height, DXGI_FORMAT_UNKNOWN, 0);
        if (FAILED(hr)) return hr;
        hr = make_target();
        if (FAILED(hr)) return hr;
        ++resizes;
    }
    if (!target) return E_FAIL;
    float color[4] = {0.1f, 0.4f, 0.8f, 1.0f};
    /* Keep the initial color for readback, then show input feedback. */
    if (pixels >= 2 && keys) color[0] = 0.8f;
    if (pixels >= 2 && clicks) color[1] = 0.8f;
    ID3D11DeviceContext_ClearRenderTargetView(context, target, color);
    if (!pixels || (resizes && pixels == 1)) {
        HRESULT hr = check_pixel();
        if (FAILED(hr)) return hr;
    }
    HRESULT hr = IDXGISwapChain_Present(chain, 1, extended ? DXGI_PRESENT_DO_NOT_WAIT : 0);
    if (extended && hr == DXGI_ERROR_WAS_STILL_DRAWING) return S_OK;
    if (SUCCEEDED(hr)) ++frames;
    return hr;
}
static void inject_input(void) {
    INPUT input[2] = {0};
    input[0].type = INPUT_KEYBOARD; input[0].ki.wVk = 'A';
    input[1] = input[0]; input[1].ki.dwFlags = KEYEVENTF_KEYUP;
    SendInput(2, input, sizeof(INPUT));
    POINT point = {80, 80};
    ClientToScreen(window, &point);
    SetCursorPos(point.x, point.y);
    INPUT mouse[2] = {0};
    mouse[0].type = INPUT_MOUSE; mouse[0].mi.dwFlags = MOUSEEVENTF_LEFTDOWN;
    mouse[1].type = INPUT_MOUSE; mouse[1].mi.dwFlags = MOUSEEVENTF_LEFTUP;
    SendInput(2, mouse, sizeof(INPUT));
}
static void report(void) {
    WCHAR path[1024];
    DWORD n = GetEnvironmentVariableW(L"CR_GUI_REPORT", path, 1024);
    if (!n || n >= 1024) return;
    HANDLE f = CreateFileW(path, GENERIC_WRITE, 0, 0, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, 0);
    if (f == INVALID_HANDLE_VALUE) return;
    char text[1024];
    unsigned p95 = 0, cumulative = 0;
    for (unsigned i = 0; i <= 1000; ++i) {
        cumulative += frame_bins[i];
        if (frames && cumulative * 100ULL >= frames * 95ULL) { p95 = i; break; }
    }
    int count = wsprintfA(text,
        "frames=%u\nresizes=%u\nfocus=%u\nkeys=%u\nclicks=%u\npixel_checks=%u\nclosed=%u\nbridge=%u\nfailure=%08x\navg_frame_us=%u\n"
        "focus_lost=%u\nfullscreen_changes=%u\nsecondary_created=%u\nsecondary_frames=%u\nmax_frame_us=%u\np95_frame_ms=%u\nextended_error=%u\n",
        frames, resizes, focus, keys, clicks, pixels, closed, bridge_ok,
        (unsigned)failure, frames ? (unsigned)(frame_us / frames) : 0,
        focus_lost, fullscreen_changes, secondary_created, secondary_frames,
        (unsigned)max_frame_us, p95, extended_error);
    DWORD written;
    WriteFile(f, text, count, &written, 0); CloseHandle(f);
}
static void progress(const char *stage) {
    WCHAR path[1024];
    DWORD n = GetEnvironmentVariableW(L"CR_GUI_PROGRESS", path, 1024);
    if (!n || n >= 1024) return;
    HANDLE f = CreateFileW(path, GENERIC_WRITE, FILE_SHARE_READ, 0, CREATE_ALWAYS,
                           FILE_ATTRIBUTE_NORMAL, 0);
    if (f == INVALID_HANDLE_VALUE) return;
    DWORD length = 0, written;
    while (stage[length]) ++length;
    WriteFile(f, stage, length, &written, 0);
    CloseHandle(f);
}
#include "hardware_mode.inc"

void entry(void) {
    WCHAR flag[8];
    testing = GetEnvironmentVariableW(L"CR_GUI_TEST", flag, 8) != 0;
    extended = GetEnvironmentVariableW(L"CR_GUI_HARDWARE", flag, 8) != 0;
    HINSTANCE instance = GetModuleHandleW(0);
    WNDCLASSW cls = {0};
    cls.lpfnWndProc = window_proc; cls.hInstance = instance;
    cls.lpszClassName = L"CrD3D11Window";
    cls.hCursor = LoadCursorW(0, MAKEINTRESOURCEW(32512));
    if (!RegisterClassW(&cls)) { failure = HRESULT_FROM_WIN32(GetLastError()); report(); ExitProcess(1); }
    window = CreateWindowExW(0, cls.lpszClassName, extended ? L"Runtime hardware test - click this window" : L"Runtime D3D11 test",
        WS_OVERLAPPEDWINDOW, CW_USEDEFAULT, CW_USEDEFAULT, 640, 480, 0, 0, instance, 0);
    if (!window) { failure = HRESULT_FROM_WIN32(GetLastError()); report(); ExitProcess(2); }
    progress("initializing-graphics");
    ShowWindow(window, SW_SHOW); UpdateWindow(window);
    failure = initialize_graphics();
    if (FAILED(failure)) { report(); ExitProcess(3); }
    progress("graphics-ready");
    bridge_ok = bridge_probe();
    LARGE_INTEGER freq, prev, now;
    QueryPerformanceFrequency(&freq); QueryPerformanceCounter(&prev);
    ULONGLONG start = GetTickCount64();
    int resized = 0, injected = 0, closing = 0, quit = 0;
    if (extended) hardware_start(instance);
    MSG msg;
    ULONGLONG heartbeat = 0;
    while (!quit) {
        while (PeekMessageW(&msg, 0, 0, 0, PM_REMOVE)) {
            if (msg.message == WM_QUIT) { quit = 1; break; }
            TranslateMessage(&msg); DispatchMessageW(&msg);
        }
        if (quit) break;
        ULONGLONG elapsed = GetTickCount64() - start;
        int mark = extended && elapsed / 5000 != heartbeat;
        if (mark) { heartbeat = elapsed / 5000; progress("hardware-step"); }
        if (extended && hardware_step(elapsed)) {
            PostMessageW(window, WM_CLOSE, 0, 0);
        }
        if (testing && elapsed > 200 && !resized) {
            SetForegroundWindow(window); SetFocus(window);
            SetWindowPos(window, 0, 0, 0, 760, 540, SWP_NOMOVE | SWP_NOZORDER);
            resized = 1;
        }
        if (testing && elapsed > 600 && !injected) { inject_input(); injected = 1; }
        if (mark) progress("drawing-primary");
        unsigned previous_frames = frames;
        failure = draw();
        if (FAILED(failure)) { PostMessageW(window, WM_CLOSE, 0, 0); continue; }
        if (frames != previous_frames) {
        QueryPerformanceCounter(&now);
        unsigned long long delta = (unsigned long long)(now.QuadPart - prev.QuadPart) * 1000000ULL / freq.QuadPart;
        frame_us += delta;
        if (delta > max_frame_us) max_frame_us = delta;
        unsigned bin = delta / 1000 > 1000 ? 1000 : (unsigned)(delta / 1000);
        ++frame_bins[bin];
        prev = now;
        }
        if (testing && !closing &&
            ((frames > 3 && resizes > 1 && focus && keys && clicks && pixels >= 2 && bridge_ok)
             || elapsed > 15000)) {
            closing = 1; PostMessageW(window, WM_CLOSE, 0, 0);
        }
        if (mark) progress("loop-running");
        Sleep(1);
    }
    progress("begin-teardown");
    if (extended) { report(); hardware_stop(); }
    progress("release-primary-target");
    if (target) ID3D11RenderTargetView_Release(target);
    progress("release-primary-chain");
    if (chain) IDXGISwapChain_Release(chain);
    progress("release-context");
    if (context) ID3D11DeviceContext_Release(context);
    if (device) ID3D11Device_Release(device);
    progress("destroy-primary-window");
    if (window && IsWindow(window)) DestroyWindow(window);
    progress("teardown-complete");
    report();
    ExitProcess(FAILED(failure) || (testing && !(frames > 3 && resizes > 1 && focus && keys &&
                    clicks && pixels >= 2 && bridge_ok && closed)) ? 4 : 0);
}
