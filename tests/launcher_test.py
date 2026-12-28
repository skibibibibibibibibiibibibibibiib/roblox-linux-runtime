import os
import pathlib
import subprocess
import tempfile

launcher = pathlib.Path("build/roblox-linux-launcher").resolve()
with tempfile.TemporaryDirectory() as directory:
    root = pathlib.Path(directory)
    runner = root / "test runner"
    runner.write_text('#!/bin/sh\nprintf "%s\\n" "$@"\n')
    runner.chmod(0o755)
    player = root / "player file.exe"
    player.touch()
    env = dict(os.environ, XDG_CONFIG_HOME=str(root / "config"))
    uri = "roblox-player:example with spaces"
    result = subprocess.run([launcher, "--wine", runner, "--player", player, "--uri", uri],
                            env=env, text=True, capture_output=True)
    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines() == [str(player), uri]
    missing = subprocess.run([launcher, "--player", root / "missing"], env=env, capture_output=True)
    assert missing.returncode == 2
    config = root / "config/roblox-linux-runtime/launcher.conf"
    config.parent.mkdir(parents=True)
    config.write_text(f"player={player}\nwine={runner}\n")
    result = subprocess.run([launcher], env=env, text=True, capture_output=True)
    assert result.returncode == 0 and result.stdout.strip() == str(player)
    print("Launcher tests passed")
