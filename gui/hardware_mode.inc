/* Extended desktop test. Only this application's windows are manipulated. */
static HWND second_window;
static IDXGISwapChain *second_chain;
static ID3D11RenderTargetView *second_target;
static WINDOWPLACEMENT saved_placement;
static int fullscreen, phase;
static ULONGLONG hardware_duration = 45000;

static void hardware_start(HINSTANCE instance) {
    (void)instance;
    WCHAR value[16];
    DWORD n = GetEnvironmentVariableW(L"CR_GUI_SECONDS", value, 16);
    if (n && n < 16) {
        unsigned seconds = 0;
        for (DWORD i = 0; i < n; ++i) {
            if (value[i] < '0' || value[i] > '9') { seconds = 0; break; }
            seconds = seconds * 10 + value[i] - '0';
            if (seconds > 3600) { seconds = 0; break; }
        }
        if (seconds >= 15) hardware_duration = seconds * 1000ULL;
    }
}
static int toggle_fullscreen(int enable) {
    if (enable) {
        saved_placement.length = sizeof(saved_placement);
        MONITORINFO info = {sizeof(info)};
        if (!GetWindowPlacement(window, &saved_placement) ||
            !GetMonitorInfoW(MonitorFromWindow(window, MONITOR_DEFAULTTONEAREST), &info)) return 0;
        SetWindowLongPtrW(window, GWL_STYLE, WS_POPUP | WS_VISIBLE);
        if (!SetWindowPos(window, HWND_TOP, info.rcMonitor.left, info.rcMonitor.top,
            info.rcMonitor.right - info.rcMonitor.left, info.rcMonitor.bottom - info.rcMonitor.top,
            SWP_FRAMECHANGED | SWP_SHOWWINDOW)) return 0;
    } else {
        SetWindowLongPtrW(window, GWL_STYLE, WS_OVERLAPPEDWINDOW | WS_VISIBLE);
        if (!SetWindowPlacement(window, &saved_placement) ||
            !SetWindowPos(window, 0, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE |
                          SWP_NOZORDER | SWP_FRAMECHANGED)) return 0;
    }
    fullscreen = enable; ++fullscreen_changes;
    return 1;
}
static HRESULT create_secondary(HINSTANCE instance) {
    second_window = CreateWindowExW(0, L"CrD3D11Window", L"Runtime second window",
        WS_OVERLAPPEDWINDOW, CW_USEDEFAULT, CW_USEDEFAULT, 420, 320, 0, 0, instance, 0);
    if (!second_window) return E_FAIL;
    IDXGIDevice *dxgi_device = 0;
    IDXGIAdapter *adapter = 0;
    IDXGIFactory *factory = 0;
    HRESULT hr = ID3D11Device_QueryInterface(device, &IID_IDXGIDevice, (void **)&dxgi_device);
    if (SUCCEEDED(hr)) hr = IDXGIDevice_GetAdapter(dxgi_device, &adapter);
    if (SUCCEEDED(hr)) hr = IDXGIAdapter_GetParent(adapter, &IID_IDXGIFactory, (void **)&factory);
    if (SUCCEEDED(hr)) {
        DXGI_SWAP_CHAIN_DESC desc = {0};
        desc.BufferCount = 2; desc.BufferDesc.Format = DXGI_FORMAT_R8G8B8A8_UNORM;
        desc.BufferUsage = DXGI_USAGE_RENDER_TARGET_OUTPUT;
        desc.OutputWindow = second_window; desc.SampleDesc.Count = 1;
        desc.Windowed = TRUE; desc.SwapEffect = DXGI_SWAP_EFFECT_DISCARD;
        hr = IDXGIFactory_CreateSwapChain(factory, (IUnknown *)device, &desc, &second_chain);
    }
    if (factory) IDXGIFactory_Release(factory);
    if (adapter) IDXGIAdapter_Release(adapter);
    if (dxgi_device) IDXGIDevice_Release(dxgi_device);
    if (SUCCEEDED(hr)) {
        ID3D11Texture2D *buffer = 0;
        hr = IDXGISwapChain_GetBuffer(second_chain, 0, &texture_iid, (void **)&buffer);
        if (SUCCEEDED(hr)) {
            hr = ID3D11Device_CreateRenderTargetView(device, (ID3D11Resource *)buffer, 0, &second_target);
            ID3D11Texture2D_Release(buffer);
        }
    }
    if (SUCCEEDED(hr)) { ShowWindow(second_window, SW_SHOW); secondary_created = 1; }
    return hr;
}
static int hardware_step(ULONGLONG elapsed) {
    HINSTANCE instance = GetModuleHandleW(0);
    if (phase == 0 && elapsed >= 1500) {
        progress("enter-fullscreen");
        if (!toggle_fullscreen(1)) extended_error = 1;
        ++phase;
    }
    if (phase == 1 && elapsed >= 3000) {
        progress("restore-window");
        if (!toggle_fullscreen(0)) extended_error = 1;
        ++phase;
    }
    if (phase == 2 && elapsed >= 4500) {
        progress("create-secondary");
        HRESULT hr = create_secondary(instance);
        if (FAILED(hr)) { failure = hr; extended_error = 1; }
        else { SetForegroundWindow(second_window); SetFocus(second_window); }
        ++phase;
    }
    if (phase == 3 && elapsed >= 6000) {
        progress("focus-and-input");
        SetForegroundWindow(window); SetFocus(window);
        /* Synthetic keyboard input is sent only if this test window has focus.
           Mouse input is sent only when the pointer is over this test window. */
        if (GetForegroundWindow() == window) {
            INPUT key[2] = {0};
            key[0].type = INPUT_KEYBOARD; key[0].ki.wVk = 'A';
            key[1] = key[0]; key[1].ki.dwFlags = KEYEVENTF_KEYUP;
            SendInput(2, key, sizeof(INPUT));
            POINT point;
            if (GetCursorPos(&point) && WindowFromPoint(point) == window) {
                INPUT mouse[2] = {0};
                mouse[0].type = INPUT_MOUSE; mouse[0].mi.dwFlags = MOUSEEVENTF_LEFTDOWN;
                mouse[1].type = INPUT_MOUSE; mouse[1].mi.dwFlags = MOUSEEVENTF_LEFTUP;
                SendInput(2, mouse, sizeof(INPUT));
            }
        }
        SetWindowTextW(window, L"Runtime hardware test - press A and click this window");
        ++phase;
    }
    if (second_target && second_chain) {
        const float color[4] = {0.6f, 0.2f, 0.3f, 1.0f};
        ID3D11DeviceContext_ClearRenderTargetView(context, second_target, color);
        HRESULT hr = IDXGISwapChain_Present(second_chain, 0, DXGI_PRESENT_DO_NOT_WAIT);
        if (hr == DXGI_ERROR_WAS_STILL_DRAWING) { /* Try again on the next loop. */ }
        else if (SUCCEEDED(hr)) ++secondary_frames;
        else { failure = hr; extended_error = 1; }
    }
    return elapsed >= hardware_duration || extended_error;
}
static void hardware_stop(void) {
    if (fullscreen) toggle_fullscreen(0);
    progress("release-secondary-target");
    if (second_target) ID3D11RenderTargetView_Release(second_target);
    progress("release-secondary-chain");
    if (second_chain) IDXGISwapChain_Release(second_chain);
    progress("destroy-secondary-window");
    if (second_window && IsWindow(second_window)) DestroyWindow(second_window);
}
