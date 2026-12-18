"""Install a rendered marketplace into an isolated Codex home and discover local tools."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path


def run(market, temp):
    cli = shutil.which("codex")
    assert cli, "Install Codex CLI to run the plugin launch test"
    name = "bollovideo-staging"
    local = name + "-local"
    home = temp / "home"
    home.mkdir()
    env = dict(os.environ, CODEX_HOME=str(home))
    source = temp / "market with spaces"
    shutil.copytree(market, source)
    # Make the test independent of any real stored credentials, even on a developer machine.
    target = "video.bollo.test." + uuid.uuid4().hex
    for file in ("bridge.py", "bridge.cs"):
        path = source / "plugins" / name / file
        contents = path.read_text(encoding="utf-8")
        assert "video.bollo.staging.codex" in contents
        path.write_text(contents.replace("video.bollo.staging.codex", target), encoding="utf-8")
    if os.name == "nt":
        # Only static milestones, no credentials, paths, or JSON-RPC payloads.
        env["RUST_LOG"] = "codex_rmcp_client::program_resolver=debug,codex_rmcp_client::stdio_server_launcher=info"
        folder = source / "plugins" / name
        cmd = folder / "bridge.cmd"
        cmd.write_text(cmd.read_text().replace("setlocal", 'setlocal\necho launcher>>"%~dp0startup.log"')
                       .replace("try { Add-Type", "try { [IO.File]::AppendAllText('startup.log','shell '); Add-Type")
                       .replace("[BolloBridge]::Run()", "[IO.File]::AppendAllText('startup.log','compiled '); [BolloBridge]::Run()")
                       .replace("catch { exit", "catch { [IO.File]::AppendAllText('startup.log','failure '); exit"))
        cs = folder / "bridge.cs"
        code = cs.read_text()
        for marker, step in [("string line;\n        while ((line = input", "ready"),
                             ("var request = (Json)json.DeserializeObject(line);", "input"),
                             ("var result = Handle(", "handling"), ("output.Flush();", "writing")]:
            code = code.replace(marker, 'File.AppendAllText("startup.log", "' + step + ' "); ' + marker)
        cs.write_text(code)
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
            if "connect_account" not in server["tools"]:
                for mark in home.rglob("startup.log"):
                    print("Launch milestones:", mark.read_text(errors="ignore"))
            assert "connect_account" in server["tools"], server.get("toolsError")
            print("Codex discovered connect_account")
        finally:
            process.stdin.close()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.terminate()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        run(Path(sys.argv[1]), Path(tmp))
