"""Install a rendered marketplace into an isolated Codex home and discover local tools."""

import errno
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path


def run(market, temp):
    cli = shutil.which("codex")
    assert cli, "Install Codex CLI to run the plugin launch test"
    manifest = market / ".agents/plugins/marketplace.json"
    name = json.loads(manifest.read_text(encoding="utf-8"))["name"]
    namespace = {"bollovideo": "live", "bollovideo-staging": "staging"}[name]
    service = f"video.bollo.{namespace}.codex"
    local = name + "-local"
    home = temp / "home"
    home.mkdir()
    env = dict(os.environ, CODEX_HOME=str(home))
    source = temp / "market with spaces"
    # The production marketplace lives at the repo root. Copy only the plugin being tested.
    (source / ".agents/plugins").mkdir(parents=True)
    shutil.copy2(manifest, source / ".agents/plugins")
    shutil.copytree(market / "plugins" / name, source / "plugins" / name,
                    ignore=shutil.ignore_patterns("__pycache__"))
    # Make the test independent of any real stored credentials, even on a developer machine.
    target = "video.bollo.test." + uuid.uuid4().hex
    for file in ("bridge.py", "bridge.cs"):
        path = source / "plugins" / name / file
        contents = path.read_text(encoding="utf-8")
        if service not in contents:
            raise ValueError(f"Unexpected credential namespace in {file}")
        path.write_text(contents.replace(service, target), encoding="utf-8")
    for args in (["marketplace", "add", str(source)], ["add", name + "@" + name]):
        subprocess.run([cli, "plugin", *args], cwd=temp, env=env, check=True, timeout=45)

    messages = [
        {"id": 1, "method": "initialize", "params": {
            "clientInfo": {"name": "bollo-smoke", "version": "1.0"}}},
        {"method": "initialized"},
        {"id": 2, "method": "mcpServerStatus/list", "params": {
            "serverName": local, "detail": "toolsAndAuthOnly"}},
    ]
    with subprocess.Popen([cli, "app-server"], env=env, cwd=temp, stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, encoding="utf-8") as process:
        try:
            for message in messages:
                print(json.dumps(message), file=process.stdin, flush=True)
                if "id" in message:
                    reply = next(r for r in map(json.loads, process.stdout) if r.get("id") == message["id"])
                    assert "result" in reply, message["method"]
            server = next(s for s in reply["result"]["data"] if s["name"] == local)
            assert "connect_account" in server["tools"], server.get("toolsError")
            print(f"Codex discovered {local}.connect_account")
        finally:
            process.stdin.close()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.terminate()


if __name__ == "__main__":
    temp = tempfile.TemporaryDirectory()
    try:
        run(Path(sys.argv[1]), Path(temp.name))
    finally:
        # A background Git process can briefly keep Codex's curated plugin cache open.
        for attempt in range(31):
            try:
                temp.cleanup()
                break
            except OSError as error:
                busy = (getattr(error, "winerror", None) in (5, 32, 145)
                        or error.errno in (errno.ENOTEMPTY, errno.ENOENT))
                if not busy or attempt == 30:
                    raise
                time.sleep(1)
