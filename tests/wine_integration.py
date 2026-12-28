"""Run a real PE test under Wine and require Linux backend call evidence."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time

root = Path(__file__).resolve().parents[1]
wine = os.environ.get("WINE") or shutil.which("wine")
if not wine:
    raise SystemExit("Wine not found. Set WINE to the Wine executable.")
wine = shutil.which(wine) or str(Path(wine).resolve())
with tempfile.TemporaryDirectory(prefix="cr-wine-test-") as directory:
    tmp = Path(directory)
    channel = tmp / "channel"
    log = tmp / "service.log"
    env = dict(os.environ)
    env.update(WINEPREFIX=str(tmp / "prefix"), WINEDEBUG="-all",
               WINEDLLOVERRIDES="compatwin=n",
               CR_BRIDGE_FILE="Z:" + str(channel).replace("/", "\\"))
    with log.open("w") as stream:
        service = subprocess.Popen([root / "build/bridge-service", channel], stdout=stream)
        try:
            deadline = time.monotonic() + 10
            while "bridge-ready" not in log.read_text():
                if service.poll() is not None or time.monotonic() > deadline:
                    raise RuntimeError("Bridge service failed to start")
                time.sleep(0.02)
            run = subprocess.run([wine, str(root / "build/bridge/windows-sync.exe")],
                                 cwd=root / "build/bridge", env=env, timeout=120,
                                 text=True, capture_output=True)
            print("Wine exit:", run.returncode)
            if run.stdout: print(run.stdout)
            if run.stderr: print(run.stderr)
            evidence = log.read_text()
            print(evidence)
            if run.returncode != 0:
                raise SystemExit("Windows test failed")
            operations = [int(line.split()[0].split("=")[1])
                          for line in evidence.splitlines() if line.startswith("operation=")]
            if operations != [1, 4, 4, 2, 3, 5, 2]:
                raise SystemExit(f"Unexpected Linux backend calls: {operations}")
            print("PASS: PE executable called Linux-backed synchronization APIs")
        finally:
            service.terminate()
            try:
                service.wait(timeout=5)
            except subprocess.TimeoutExpired:
                service.kill()
                service.wait()
