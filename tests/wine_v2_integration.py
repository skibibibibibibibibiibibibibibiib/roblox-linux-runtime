"""Exercise concurrent real PE clients and verify Linux dispatch evidence."""
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time

root = Path(__file__).resolve().parents[1]
wine = os.environ.get("WINE") or shutil.which("wine")
if not wine:
    raise SystemExit("Wine not found. Set WINE to the Wine executable.")
wine = shutil.which(wine) or str(Path(wine).resolve())
with tempfile.TemporaryDirectory(prefix="cr-wine-v2-") as directory:
    tmp = Path(directory)
    log = tmp / "server.log"
    with log.open("w") as stream:
        server = subprocess.Popen([root / "build/bridge-v2-server"], stdout=stream)
        try:
            deadline = time.monotonic() + 10
            port = None
            while not port:
                match = re.search(r"ready port=(\d+)", log.read_text())
                if match:
                    port = match.group(1)
                    break
                if server.poll() is not None or time.monotonic() > deadline:
                    raise RuntimeError("Bridge server failed to start")
                time.sleep(0.02)
            env = dict(os.environ, WINEPREFIX=str(tmp / "prefix"), WINEDEBUG="-all",
                       WINEDLLOVERRIDES="compatwin=n", CR_BRIDGE_PORT=port)
            command = [wine, str(root / "build/v2/windows-v2.exe")]
            # Initialize the Wine prefix once before starting concurrent clients.
            warm = subprocess.run(command, cwd=root / "build/v2", env=env,
                                  capture_output=True, text=True, timeout=120)
            if warm.returncode:
                raise RuntimeError(f"Initial PE run failed: {warm.returncode}\n{warm.stderr}")
            print(warm.stdout.strip())
            clients = [subprocess.Popen(command, cwd=root / "build/v2", env=env,
                                        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                       for _ in range(3)]
            try:
                for client in clients:
                    out, err = client.communicate(timeout=60)
                    if client.returncode:
                        raise RuntimeError(f"Concurrent PE failed: {client.returncode}\n{err}")
                    print(out.strip())
            finally:
                for client in clients:
                    if client.poll() is None:
                        client.kill()
                        client.wait()
            crash = subprocess.run([wine, str(root / "build/v2/windows-crash.exe")],
                                   cwd=root / "build/v2", env=env, capture_output=True,
                                   text=True, timeout=30)
            if crash.returncode != 42:
                raise RuntimeError(f"Crash test returned {crash.returncode}: {crash.stderr}")
            deadline = time.monotonic() + 10
            while log.read_text().count("session-close ") < 5 and time.monotonic() < deadline:
                time.sleep(0.05)
            evidence = log.read_text()
            calls = re.findall(r"call session=(\d+) op=(\d+) error=(\d+)", evidence)
            opens = evidence.count("session-open ")
            closes = evidence.count("session-close ")
            cleaned = evidence.count("session-cleanup released=1")
            if opens != 5 or closes != 5 or cleaned != 5:
                raise RuntimeError(f"Lifecycle mismatch opens={opens} closes={closes} cleanup={cleaned}")
            crashed_sessions = {sid for sid, op, err in calls if op == "4" and err == "6"}
            if not crashed_sessions:
                raise RuntimeError("Pending wait was not cancelled after process loss")
            for session in set(c[0] for c in calls) - crashed_sessions:
                ops = [(int(op), int(err)) for sid, op, err in calls if sid == session]
                if sum(op == 6 and err == 0 for op, err in ops) != 102:
                    raise RuntimeError(f"Missing FILETIME calls for session {session}")
                if not all(pair in ops for pair in [(1, 0), (2, 0), (3, 0), (4, 0), (5, 0), (2, 6)]):
                    raise RuntimeError(f"Missing synchronization evidence for session {session}")
            print(f"PASS: {opens} Windows sessions, {len(calls)} Linux dispatches, "
                  f"{closes} disconnects, {cleaned} abandoned events reclaimed")
        finally:
            server.terminate()
            try:
                server.wait(timeout=10)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait()
