CXX ?= c++
CLANG ?= clang
CLANG_CL ?= clang-cl
LLD_LINK ?= lld-link
CXXFLAGS ?= -O2 -g -Wall -Wextra -Wpedantic
CPPFLAGS += -Iinclude
PREFIX ?= $(HOME)/.local
BUILD := build
ABI_LINK := -L$(BUILD) -lcompat_win32 -Wl,-rpath,'$$ORIGIN:$$ORIGIN/../lib' -pthread
WINE_CRT_MAIN_OBJ ?=
WINE_UCRT_IMPORT_LIB ?=

.PHONY: all test windows-tests install clean
all: $(BUILD)/libcompat_runtime.so $(BUILD)/libcompat_win32.so $(BUILD)/roblox-linux-launcher

$(BUILD):
	mkdir -p $@

$(BUILD)/libcompat_runtime.so: src/runtime.cpp include/compat_runtime.h | $(BUILD)
	$(CXX) $(CPPFLAGS) $(CXXFLAGS) -std=c++17 -fPIC -shared -o $@ $<

$(BUILD)/libcompat_win32.so: src/win32_sync.cpp src/win32_abi.cpp include/compat_win32.h | $(BUILD)
	$(CXX) $(CPPFLAGS) $(CXXFLAGS) -std=c++17 -fPIC -shared -pthread -o $@ src/win32_sync.cpp src/win32_abi.cpp

$(BUILD)/roblox-linux-launcher: src/launcher.cpp include/compat_win32.h $(BUILD)/libcompat_win32.so | $(BUILD)
	$(CXX) $(CPPFLAGS) $(CXXFLAGS) -std=c++17 -o $@ $< $(ABI_LINK)

$(BUILD)/runtime-test: tests/runtime_test.cpp $(BUILD)/libcompat_runtime.so include/compat_runtime.h
	$(CXX) $(CPPFLAGS) $(CXXFLAGS) -std=c++17 -o $@ $< -L$(BUILD) -lcompat_runtime -Wl,-rpath,'$$ORIGIN'

$(BUILD)/win32-sync-test: tests/win32_sync_test.cpp $(BUILD)/libcompat_win32.so include/compat_win32.h
	$(CXX) $(CPPFLAGS) $(CXXFLAGS) -std=c++17 -o $@ $< $(ABI_LINK)

test: all $(BUILD)/runtime-test $(BUILD)/win32-sync-test
	./$(BUILD)/runtime-test
	./$(BUILD)/win32-sync-test
	./$(BUILD)/roblox-linux-launcher --abi-self-test
	python3 tests/launcher_test.py
	python3 tests/unicode_test.py
	python3 tests/compare_startup_test.py
	python3 tests/summarize_syscalls_test.py
	python3 tests/compare_attach_gap_test.py
	python3 tests/player_trace_test.py
	python3 tests/startup_probe_scope_test.py

# Build a real PE test and a reference Windows forwarding DLL using LLVM.
windows-tests: $(BUILD)/windows-sync.exe $(BUILD)/compatwin.dll $(BUILD)/windows-memory-decommit-probe.exe $(BUILD)/windows-startup-handshake-parent.exe $(BUILD)/windows-startup-handshake-child.exe $(BUILD)/windows-ucrt-runtime-probe.exe $(BUILD)/windows-fls-value2-probe.exe $(BUILD)/windows-fls-value2-attach-probe.exe $(BUILD)/windows-getmodulehandleex-probe.exe $(BUILD)/windows-loadlibraryex-probe.exe

$(BUILD)/compatwin.lib: tests/compatwin.def | $(BUILD)
	$(LLD_LINK) /lib /def:$< /machine:x64 /out:$@

$(BUILD)/kernel32.lib: tests/kernel32.def | $(BUILD)
	$(LLD_LINK) /lib /def:$< /machine:x64 /out:$@

$(BUILD)/windows-sync.obj: tests/windows_sync.c include/compat_win32.h | $(BUILD)
	$(CLANG) --target=x86_64-pc-windows-msvc -Iinclude -ffreestanding -fno-stack-protector -c $< -o $@

$(BUILD)/windows-sync.exe: $(BUILD)/windows-sync.obj $(BUILD)/compatwin.lib $(BUILD)/kernel32.lib
	$(LLD_LINK) /entry:entry /subsystem:console /nodefaultlib /out:$@ $^

$(BUILD)/forward.obj: tests/forward.c | $(BUILD)
	$(CLANG) --target=x86_64-pc-windows-msvc -ffreestanding -c $< -o $@

$(BUILD)/compatwin.dll: tests/forward.def $(BUILD)/forward.obj | $(BUILD)
	$(LLD_LINK) /dll /noentry /machine:x64 /def:$< /out:$@ /implib:$(BUILD)/reference-forward.lib $(BUILD)/forward.obj

install: all
	install -Dm755 $(BUILD)/roblox-linux-launcher $(DESTDIR)$(PREFIX)/bin/roblox-linux-launcher
	install -Dm755 $(BUILD)/libcompat_runtime.so $(DESTDIR)$(PREFIX)/lib/libcompat_runtime.so
	install -Dm755 $(BUILD)/libcompat_win32.so $(DESTDIR)$(PREFIX)/lib/libcompat_win32.so
	install -Dm644 include/compat_runtime.h $(DESTDIR)$(PREFIX)/include/compat_runtime.h
	install -Dm644 include/compat_win32.h $(DESTDIR)$(PREFIX)/include/compat_win32.h
	install -d $(DESTDIR)$(PREFIX)/share/applications
	sed 's|@LAUNCHER@|$(PREFIX)/bin/roblox-linux-launcher|g' desktop/roblox-linux.desktop.in > $(DESTDIR)$(PREFIX)/share/applications/roblox-linux.desktop

clean:
	rm -rf $(BUILD)

.PHONY: bridge integration-test
bridge: $(BUILD)/bridge-service $(BUILD)/bridge/compatwin.dll $(BUILD)/bridge/windows-sync.exe

$(BUILD)/bridge:
	mkdir -p $@

$(BUILD)/bridge-service: bridge/service.cpp include/bridge_protocol.h include/compat_win32.h $(BUILD)/libcompat_win32.so
	$(CXX) $(CPPFLAGS) $(CXXFLAGS) -std=c++17 -o $@ $< $(ABI_LINK)

$(BUILD)/bridge/kernel32.lib: bridge/kernel32.def | $(BUILD)/bridge
	$(LLD_LINK) /lib /def:$< /machine:x64 /out:$@

$(BUILD)/bridge/windows_bridge.obj: bridge/windows_bridge.c include/bridge_protocol.h | $(BUILD)/bridge
	$(CLANG) --target=x86_64-pc-windows-msvc -Iinclude -ffreestanding -fno-stack-protector -O2 -c $< -o $@

$(BUILD)/bridge/compatwin.dll: bridge/bridge.def $(BUILD)/bridge/windows_bridge.obj $(BUILD)/bridge/kernel32.lib
	$(LLD_LINK) /dll /noentry /nodefaultlib /def:$< /out:$@ /implib:$(BUILD)/bridge/bridge-import.lib $(BUILD)/bridge/windows_bridge.obj $(BUILD)/bridge/kernel32.lib

$(BUILD)/bridge/windows-sync.exe: $(BUILD)/windows-sync.obj $(BUILD)/compatwin.lib $(BUILD)/kernel32.lib | $(BUILD)/bridge
	$(LLD_LINK) /entry:entry /subsystem:console /nodefaultlib /out:$@ $^

integration-test: bridge
	python3 tests/wine_integration.py

.PHONY: bridge-v2 integration-v2
bridge-v2: $(BUILD)/bridge-v2-server $(BUILD)/v2/compatwin.dll $(BUILD)/v2/windows-v2.exe

$(BUILD)/v2:
	mkdir -p $@

$(BUILD)/bridge-v2-server: bridge/v2/server.cpp bridge/v2/sync_dispatch.cpp bridge/v2/time_dispatch.cpp bridge/v2/dispatch.h include/bridge_v2.h $(BUILD)/libcompat_win32.so $(BUILD)/libcompat_runtime.so
	$(CXX) $(CPPFLAGS) $(CXXFLAGS) -std=c++17 -o $@ bridge/v2/server.cpp bridge/v2/sync_dispatch.cpp bridge/v2/time_dispatch.cpp $(ABI_LINK) -lcompat_runtime

$(BUILD)/v2/kernel32.lib: bridge/v2/kernel32.def | $(BUILD)/v2
	$(LLD_LINK) /lib /def:$< /machine:x64 /out:$@

$(BUILD)/v2/ws2_32.lib: bridge/v2/ws2_32.def | $(BUILD)/v2
	$(LLD_LINK) /lib /def:$< /machine:x64 /out:$@

$(BUILD)/v2/compatwin.lib: tests/v2_imports.def | $(BUILD)/v2
	$(LLD_LINK) /lib /def:$< /machine:x64 /out:$@

$(BUILD)/v2/windows.obj: bridge/v2/windows.c include/bridge_v2.h | $(BUILD)/v2
	$(CLANG) --target=x86_64-pc-windows-msvc -Iinclude -ffreestanding -fno-stack-protector -O2 -c $< -o $@

$(BUILD)/v2/compatwin.dll: bridge/v2/bridge.def $(BUILD)/v2/windows.obj $(BUILD)/v2/kernel32.lib $(BUILD)/v2/ws2_32.lib
	$(LLD_LINK) /dll /noentry /nodefaultlib /def:$< /out:$@ /implib:$(BUILD)/v2/bridge-import.lib $(BUILD)/v2/windows.obj $(BUILD)/v2/kernel32.lib $(BUILD)/v2/ws2_32.lib

$(BUILD)/v2/windows-v2.obj: tests/windows_v2.c include/compat_win32.h | $(BUILD)/v2
	$(CLANG) --target=x86_64-pc-windows-msvc -Iinclude -ffreestanding -fno-stack-protector -O2 -c $< -o $@

$(BUILD)/v2/windows-v2.exe: $(BUILD)/v2/windows-v2.obj $(BUILD)/v2/compatwin.lib $(BUILD)/v2/kernel32.lib
	$(LLD_LINK) /entry:entry /subsystem:console /nodefaultlib /out:$@ $^

integration-v2: bridge-v2
	python3 tests/wine_v2_integration.py

bridge-v2: $(BUILD)/v2/windows-crash.exe

$(BUILD)/v2/windows-crash.obj: tests/windows_crash.c include/compat_win32.h | $(BUILD)/v2
	$(CLANG) --target=x86_64-pc-windows-msvc -Iinclude -ffreestanding -fno-stack-protector -O2 -c $< -o $@

$(BUILD)/v2/windows-crash.exe: $(BUILD)/v2/windows-crash.obj $(BUILD)/v2/compatwin.lib $(BUILD)/v2/kernel32.lib
	$(LLD_LINK) /entry:entry /subsystem:console /nodefaultlib /out:$@ $^

# Wine development headers and import libraries (override for a local build).
WINE_INCLUDE ?= $(if $(wildcard /usr/include/wine/windows/windows.h),/usr/include/wine,/usr/include/wine/wine)
WINE_LIB ?= $(if $(wildcard /usr/lib/wine/x86_64-windows/libkernel32.a),/usr/lib/wine/x86_64-windows,/usr/lib/x86_64-linux-gnu/wine/x86_64-windows)
GUI_FLAGS := --target=x86_64-pc-windows-msvc -fms-extensions -ffreestanding -fno-stack-protector -O2

.PHONY: gui gui-test
gui: $(BUILD)/v2/compatwin.dll $(BUILD)/v2/window-test.exe

$(BUILD)/v2/window-test.obj: gui/window_test.c gui/hardware_mode.inc | $(BUILD)/v2
	$(CLANG) $(GUI_FLAGS) -I$(WINE_INCLUDE)/windows -I$(WINE_INCLUDE)/msvcrt -c $< -o $@

$(BUILD)/v2/gui-bridge.obj: gui/bridge_probe.c include/compat_win32.h | $(BUILD)/v2
	$(CLANG) $(GUI_FLAGS) -Iinclude -c $< -o $@

$(BUILD)/v2/window-test.exe: $(BUILD)/v2/window-test.obj $(BUILD)/v2/gui-bridge.obj
	$(LLD_LINK) /entry:entry /subsystem:windows /nodefaultlib /out:$@ $^ $(WINE_LIB)/libd3d11.a $(WINE_LIB)/libdxgi.a $(WINE_LIB)/libdxguid.a $(WINE_LIB)/libuser32.a $(WINE_LIB)/libkernel32.a

gui-test: gui bridge-v2
	python3 tests/gui_integration.py

.PHONY: hardware-test
hardware-test: gui bridge-v2
	python3 tests/hardware_wayland.py --output "$(HARDWARE_OUTPUT)" --seconds "$(or $(HARDWARE_SECONDS),120)"

.PHONY: process-status
process-status: $(BUILD)/process-status.exe

$(BUILD)/process-status.obj: tools/process_status.c | $(BUILD)
	$(CLANG) $(GUI_FLAGS) -I$(WINE_INCLUDE)/windows -I$(WINE_INCLUDE)/msvcrt -c $< -o $@

$(BUILD)/process-status.exe: $(BUILD)/process-status.obj
	$(LLD_LINK) /entry:entry /subsystem:console /nodefaultlib /out:$@ $< $(WINE_LIB)/libkernel32.a

# This exercises status reporting with a synthetic child, not the Player.
.PHONY: process-status-test
process-status-test: process-status $(BUILD)/status-child.exe $(BUILD)/status-ntterminate-child.exe
	python3 tests/wine_process_status.py

$(BUILD)/status-child.obj: tests/windows_status_child.c | $(BUILD)
	$(CLANG) --target=x86_64-pc-windows-msvc -ffreestanding -fno-stack-protector -c $< -o $@

$(BUILD)/status-child.exe: $(BUILD)/status-child.obj $(BUILD)/kernel32.lib
	$(LLD_LINK) /entry:entry /subsystem:console /nodefaultlib /out:$@ $^

$(BUILD)/status-ntterminate-child.obj: tests/windows_ntterminate_child.c | $(BUILD)
	$(CLANG) --target=x86_64-pc-windows-msvc -ffreestanding -fno-stack-protector -c $< -o $@

$(BUILD)/status-ntterminate-child.exe: $(BUILD)/status-ntterminate-child.obj $(BUILD)/startup-kernel32.lib $(BUILD)/startup-ntdll.lib
	$(LLD_LINK) /entry:entry /subsystem:console /nodefaultlib /out:$@ $^

.PHONY: startup-probe
startup-probe: process-status $(BUILD)/windows-startup-probe.exe

$(BUILD)/startup-kernel32.lib: tests/startup_kernel32.def | $(BUILD)
	$(LLD_LINK) /lib /def:$< /machine:x64 /out:$@

$(BUILD)/vprot-kernel32.lib: tests/vprot_kernel32.def | $(BUILD)
	$(LLD_LINK) /lib /def:$< /machine:x64 /out:$@

$(BUILD)/windows-memory-decommit-probe.obj: tests/windows_memory_decommit_probe.c | $(BUILD)
	$(CLANG) --target=x86_64-pc-windows-msvc -ffreestanding -fno-stack-protector -c $< -o $@

$(BUILD)/windows-memory-decommit-probe.exe: $(BUILD)/windows-memory-decommit-probe.obj $(BUILD)/vprot-kernel32.lib
	$(LLD_LINK) /entry:entry /subsystem:console /nodefaultlib /out:$@ $^

$(BUILD)/windows-startup-probe.obj: tests/windows_startup_probe.c | $(BUILD)
	$(CLANG) --target=x86_64-pc-windows-msvc -ffreestanding -fno-stack-protector -c $< -o $@

$(BUILD)/windows-startup-probe.exe: $(BUILD)/windows-startup-probe.obj $(BUILD)/startup-kernel32.lib
	$(LLD_LINK) /entry:entry /subsystem:console /nodefaultlib /out:$@ $^

$(BUILD)/windows-startup-handshake-parent.obj: tests/windows_startup_handshake.c | $(BUILD)
	$(CLANG) --target=x86_64-pc-windows-msvc -ffreestanding -fno-stack-protector -c $< -o $@

$(BUILD)/windows-startup-handshake-child.obj: tests/windows_startup_handshake.c | $(BUILD)
	$(CLANG) --target=x86_64-pc-windows-msvc -ffreestanding -fno-stack-protector -DSTARTUP_HANDSHAKE_CHILD -c $< -o $@

$(BUILD)/startup-handshake-kernel32.lib: tests/startup_handshake_kernel32.def | $(BUILD)
	$(LLD_LINK) /lib /def:$< /machine:x64 /out:$@

$(BUILD)/windows-startup-handshake-parent.exe: $(BUILD)/windows-startup-handshake-parent.obj $(BUILD)/startup-handshake-kernel32.lib
	$(LLD_LINK) /entry:entry /subsystem:console /nodefaultlib /out:$@ $^

$(BUILD)/windows-startup-handshake-child.exe: $(BUILD)/windows-startup-handshake-child.obj $(BUILD)/startup-handshake-kernel32.lib
	$(LLD_LINK) /entry:entry /subsystem:console /nodefaultlib /out:$@ $^

$(BUILD)/ucrtbase.lib: tests/ucrtbase.def | $(BUILD)
	$(LLD_LINK) /lib /def:$< /machine:x64 /out:$@

$(BUILD)/windows-ucrt-runtime-probe.obj: tests/windows_ucrt_runtime_probe.c | $(BUILD)
	$(CLANG) --target=x86_64-pc-windows-msvc -O0 -fno-builtin -ffreestanding -fno-stack-protector -c $< -o $@

$(BUILD)/windows-ucrt-runtime-probe.exe: $(BUILD)/windows-ucrt-runtime-probe.obj $(BUILD)/ucrtbase.lib $(BUILD)/kernel32.lib
	$(LLD_LINK) /entry:entry /subsystem:console /nodefaultlib /out:$@ $^

$(BUILD)/windows-ucrt-crt-startup-probe.obj: tests/windows_ucrt_crt_startup_probe.c | $(BUILD)
	$(CLANG_CL) --target=x86_64-pc-windows-msvc /nologo /c /GS- /Zl /Fo$@ $<

$(BUILD)/windows-ucrt-crt-startup-probe.exe: $(BUILD)/windows-ucrt-crt-startup-probe.obj force-ucrt-crt-relink
	@test -n "$(WINE_CRT_MAIN_OBJ)" || (echo "Set WINE_CRT_MAIN_OBJ to Wine's built dlls/ucrtbase/x86_64-windows/crt_main.o" >&2; exit 1)
	@test -n "$(WINE_UCRT_IMPORT_LIB)" || (echo "Set WINE_UCRT_IMPORT_LIB to Wine's x86_64-windows/libucrtbase.a" >&2; exit 1)
	$(LLD_LINK) /entry:mainCRTStartup /subsystem:console /nodefaultlib /out:$@ $(BUILD)/windows-ucrt-crt-startup-probe.obj $(WINE_CRT_MAIN_OBJ) $(WINE_UCRT_IMPORT_LIB)

.PHONY: force-ucrt-crt-relink
force-ucrt-crt-relink:

.PHONY: ucrt-crt-startup-test
ucrt-crt-startup-test: $(BUILD)/windows-ucrt-crt-startup-probe.exe
	python3 tests/wine_ucrt_crt_startup.py

$(BUILD)/fls-value2-kernel32.lib: tests/fls_value2_kernel32.def | $(BUILD)
	$(LLD_LINK) /lib /def:$< /machine:x64 /out:$@

$(BUILD)/windows-fls-value2-probe.obj: tests/windows_fls_value2_probe.c | $(BUILD)
	$(CLANG) --target=x86_64-pc-windows-msvc -O0 -ffreestanding -fno-stack-protector -c $< -o $@

$(BUILD)/windows-fls-value2-probe.exe: $(BUILD)/windows-fls-value2-probe.obj $(BUILD)/fls-value2-kernel32.lib
	$(LLD_LINK) /entry:entry /subsystem:console /nodefaultlib /out:$@ $^

$(BUILD)/fls-value2-attach-kernel32.lib: tests/fls_value2_attach_kernel32.def | $(BUILD)
	$(LLD_LINK) /lib /def:$< /machine:x64 /out:$@

$(BUILD)/windows-fls-value2-attach.dll: tests/windows_fls_value2_attach_probe.c $(BUILD)/fls-value2-attach-kernel32.lib
	$(CLANG) --target=x86_64-pc-windows-msvc -O0 -ffreestanding -fno-stack-protector -c $< -o $(BUILD)/windows-fls-value2-attach-dll.obj
	$(LLD_LINK) /dll /entry:DllMain /nodefaultlib /out:$@ $(BUILD)/windows-fls-value2-attach-dll.obj $(BUILD)/fls-value2-attach-kernel32.lib

$(BUILD)/windows-fls-value2-attach-probe.exe: tests/windows_fls_value2_attach_probe.c $(BUILD)/windows-fls-value2-attach.dll $(BUILD)/fls-value2-attach-kernel32.lib
	$(CLANG) --target=x86_64-pc-windows-msvc -O0 -ffreestanding -fno-stack-protector -DATTACH_PROBE_EXE -c $< -o $(BUILD)/windows-fls-value2-attach-exe.obj
	$(LLD_LINK) /entry:entry /subsystem:console /nodefaultlib /out:$@ $(BUILD)/windows-fls-value2-attach-exe.obj $(BUILD)/fls-value2-attach-kernel32.lib

$(BUILD)/getmodulehandleex-kernel32.lib: tests/getmodulehandleex_kernel32.def | $(BUILD)
	$(LLD_LINK) /lib /def:$< /machine:x64 /out:$@

$(BUILD)/windows-getmodulehandleex-probe.obj: tests/windows_getmodulehandleex_probe.c | $(BUILD)
	$(CLANG) --target=x86_64-pc-windows-msvc -O0 -ffreestanding -fno-stack-protector -c $< -o $@

$(BUILD)/windows-getmodulehandleex-probe.exe: $(BUILD)/windows-getmodulehandleex-probe.obj $(BUILD)/getmodulehandleex-kernel32.lib
	$(LLD_LINK) /entry:entry /subsystem:console /nodefaultlib /out:$@ $^

$(BUILD)/loadlibraryex-kernel32.lib: tests/loadlibraryex_kernel32.def | $(BUILD)
	$(LLD_LINK) /lib /def:$< /machine:x64 /out:$@

$(BUILD)/windows-loadlibraryex-probe.obj: tests/windows_loadlibraryex_probe.c | $(BUILD)
	$(CLANG) --target=x86_64-pc-windows-msvc -O0 -ffreestanding -fno-stack-protector -c $< -o $@

$(BUILD)/windows-loadlibraryex-probe.exe: $(BUILD)/windows-loadlibraryex-probe.obj $(BUILD)/loadlibraryex-kernel32.lib
	$(LLD_LINK) /entry:entry /subsystem:console /nodefaultlib /out:$@ $^

.PHONY: fls-value2-test
fls-value2-test: $(BUILD)/windows-fls-value2-probe.exe $(BUILD)/windows-fls-value2-attach-probe.exe
	python3 tests/wine_fls_value2.py

.PHONY: getmodulehandleex-test
getmodulehandleex-test: $(BUILD)/windows-getmodulehandleex-probe.exe
	python3 tests/wine_getmodulehandleex.py

.PHONY: loadlibraryex-test
loadlibraryex-test: $(BUILD)/windows-loadlibraryex-probe.exe
	python3 tests/wine_loadlibraryex.py

$(BUILD)/fls-kernel32.lib: tests/fls_kernel32.def | $(BUILD)
	$(LLD_LINK) /lib /def:$< /machine:x64 /out:$@

$(BUILD)/windows-fls-probe.obj: tests/windows_fls_probe.c | $(BUILD)
	$(CLANG) --target=x86_64-pc-windows-msvc -ffreestanding -fno-stack-protector -c $< -o $@

$(BUILD)/windows-fls-probe.exe: $(BUILD)/windows-fls-probe.obj $(BUILD)/fls-kernel32.lib
	$(LLD_LINK) /entry:entry /subsystem:console /nodefaultlib /out:$@ $^

$(BUILD)/windows-fls-attach-probe.dll: tests/windows_fls_attach_probe.c $(BUILD)/startup-kernel32.lib | $(BUILD)
	$(CLANG) --target=x86_64-pc-windows-msvc -ffreestanding -fno-stack-protector -c $< -o $(BUILD)/windows-fls-attach-probe-dll.obj
	$(LLD_LINK) /dll /entry:DllMain /nodefaultlib /out:$@ $(BUILD)/windows-fls-attach-probe-dll.obj $(BUILD)/startup-kernel32.lib

$(BUILD)/windows-fls-attach-probe.exe: tests/windows_fls_attach_probe.c $(BUILD)/windows-fls-attach-probe.dll $(BUILD)/startup-kernel32.lib
	$(CLANG) --target=x86_64-pc-windows-msvc -ffreestanding -fno-stack-protector -c $< -DATTACH_PROBE_EXE -o $(BUILD)/windows-fls-attach-probe-exe.obj
	$(LLD_LINK) /entry:entry /subsystem:console /nodefaultlib /out:$@ $(BUILD)/windows-fls-attach-probe-exe.obj $(BUILD)/startup-kernel32.lib

$(BUILD)/startup-ntdll.lib: tests/startup_ntdll.def | $(BUILD)
	$(LLD_LINK) /lib /def:$< /machine:x64 /out:$@

$(BUILD)/windows-harderror-probe.obj: tests/windows_harderror_probe.c | $(BUILD)
	$(CLANG) --target=x86_64-pc-windows-msvc -ffreestanding -fno-stack-protector -c $< -o $@

$(BUILD)/windows-harderror-probe.exe: $(BUILD)/windows-harderror-probe.obj $(BUILD)/startup-kernel32.lib $(BUILD)/startup-ntdll.lib
	$(LLD_LINK) /entry:entry /subsystem:console /nodefaultlib /out:$@ $^

$(BUILD)/windows-harderror-text-probe.obj: tests/windows_harderror_text_probe.c | $(BUILD)
	$(CLANG) --target=x86_64-pc-windows-msvc -ffreestanding -fno-stack-protector -c $< -o $@

$(BUILD)/windows-harderror-text-probe.exe: $(BUILD)/windows-harderror-text-probe.obj $(BUILD)/startup-kernel32.lib $(BUILD)/startup-ntdll.lib
	$(LLD_LINK) /entry:entry /subsystem:console /nodefaultlib /out:$@ $^

.PHONY: harderror-text-test
harderror-text-test: $(BUILD)/windows-harderror-text-probe.exe
	python3 tests/wine_harderror_text.py

$(BUILD)/windows-systeminfo-probe.obj: tests/windows_systeminfo_probe.c | $(BUILD)
	$(CLANG) --target=x86_64-pc-windows-msvc -ffreestanding -fno-stack-protector -c $< -o $@

$(BUILD)/windows-systeminfo-probe.exe: $(BUILD)/windows-systeminfo-probe.obj $(BUILD)/startup-kernel32.lib $(BUILD)/startup-ntdll.lib
	$(LLD_LINK) /entry:entry /subsystem:console /nodefaultlib /out:$@ $^

$(BUILD)/registry-metadata.lib: tests/registry_metadata.def | $(BUILD)
	$(LLD_LINK) /lib /def:$< /machine:x64 /out:$@

$(BUILD)/windows-registry-metadata-probe.obj: tests/windows_registry_metadata_probe.c | $(BUILD)
	$(CLANG) --target=x86_64-pc-windows-msvc -ffreestanding -fno-stack-protector -c $< -o $@

$(BUILD)/windows-registry-metadata-probe.exe: $(BUILD)/windows-registry-metadata-probe.obj $(BUILD)/registry-metadata.lib $(BUILD)/startup-kernel32.lib
	$(LLD_LINK) /entry:entry /subsystem:console /nodefaultlib /out:$@ $^

$(BUILD)/windows-registry-metadata-attach-dll.obj: tests/windows_registry_metadata_attach_dll.c | $(BUILD)
	$(CLANG) --target=x86_64-pc-windows-msvc -ffreestanding -fno-stack-protector -c $< -o $@

$(BUILD)/windows-registry-metadata-attach.dll: $(BUILD)/windows-registry-metadata-attach-dll.obj $(BUILD)/registry-metadata.lib tests/registry_metadata_attach.def
	$(LLD_LINK) /dll /entry:DllMain /nodefaultlib /out:$@ /implib:$(BUILD)/registry-metadata-attach.lib /def:tests/registry_metadata_attach.def $(BUILD)/windows-registry-metadata-attach-dll.obj $(BUILD)/registry-metadata.lib

$(BUILD)/windows-registry-metadata-attach-main.obj: tests/windows_registry_metadata_attach_main.c | $(BUILD)
	$(CLANG) --target=x86_64-pc-windows-msvc -ffreestanding -fno-stack-protector -c $< -o $@

$(BUILD)/windows-registry-metadata-attach.exe: $(BUILD)/windows-registry-metadata-attach-main.obj $(BUILD)/windows-registry-metadata-attach.dll $(BUILD)/startup-kernel32.lib
	$(LLD_LINK) /entry:entry /subsystem:console /nodefaultlib /out:$@ $(BUILD)/windows-registry-metadata-attach-main.obj $(BUILD)/registry-metadata-attach.lib $(BUILD)/startup-kernel32.lib

.PHONY: startup-probes
startup-probes: startup-probe $(BUILD)/windows-fls-probe.exe $(BUILD)/windows-fls-attach-probe.exe $(BUILD)/windows-harderror-probe.exe $(BUILD)/windows-registry-metadata-probe.exe $(BUILD)/windows-registry-metadata-attach.exe $(BUILD)/windows-memory-decommit-probe.exe $(BUILD)/windows-startup-handshake-parent.exe $(BUILD)/windows-startup-handshake-child.exe $(BUILD)/windows-ucrt-runtime-probe.exe $(BUILD)/windows-fls-value2-probe.exe $(BUILD)/windows-fls-value2-attach-probe.exe

.PHONY: startup-probe-test
startup-probe-test: process-status-test build/windows-startup-probe.exe build/windows-fls-probe.exe build/windows-fls-attach-probe.exe build/windows-harderror-probe.exe build/windows-registry-metadata-probe.exe build/windows-registry-metadata-attach.exe build/windows-memory-decommit-probe.exe build/windows-startup-handshake-parent.exe build/windows-startup-handshake-child.exe build/windows-ucrt-runtime-probe.exe
	python3 tests/wine_startup_probes.py
