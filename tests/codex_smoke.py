"""Install a rendered marketplace into an isolated Codex home and discover local tools."""

from concurrent.futures import ThreadPoolExecutor
import json
import os
import shutil
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path


def run(market, temp, variant):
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
        script = cmd.read_text()
        if variant == 'provider':
            script = script[:script.index('try {')] + """try { $opts = [System.CodeDom.Compiler.CompilerParameters]::new(); $opts.GenerateInMemory = $true; $opts.ReferencedAssemblies.AddRange([string[]]@('System.dll','System.Web.Extensions.dll')); $compiler = [Microsoft.CSharp.CSharpCodeProvider]::new(); $assembly = $compiler.CompileAssemblyFromFile($opts, [string[]]@([IO.Path]::GetFullPath('bridge.cs'))); if($assembly.Errors.HasErrors) { exit 1 }; $assembly.CompiledAssembly.GetType('BolloBridge').GetMethod('Run').Invoke($null,$null) } catch { exit 1 }"
exit /b %ERRORLEVEL%
"""
        if variant == 'compiler':
            script = script[:script.index('"%SystemRoot%')] + r""""%SystemRoot%\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /nologo /r:System.Web.Extensions.dll /out:check.exe bridge.cs <NUL
if errorlevel 1 exit /b 1
echo compiled>>startup.log
.\check.exe
"""
        cmd.write_text(script.replace("setlocal", 'setlocal\necho launcher>>"%~dp0startup.log"')
                       .replace("try { ", "try { [IO.File]::AppendAllText('startup.log','shell '); ")
                       .replace("[BolloBridge]::Run()", "[IO.File]::AppendAllText('startup.log','compiled '); [BolloBridge]::Run()")
                       .replace("catch { exit", "catch { [IO.File]::AppendAllText('startup.log','failure '); exit"))
        cs = folder / "bridge.cs"
        code = cs.read_text() + "\\npublic class Smoke {public static void Main(){BolloBridge.Run();}}"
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
                    print(variant, "Launch milestones:", mark.read_text(errors="ignore"))
            assert "connect_account" in server["tools"], server.get("toolsError")
            print(variant, "Codex discovered connect_account")
        finally:
            process.stdin.close()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.terminate()


def attempt(variant):
    try:
        with tempfile.TemporaryDirectory() as tmp:
            run(Path(sys.argv[1]), Path(tmp), variant)
        return True
    except Exception as exc:
        print(variant, str(exc))
        return False


if __name__ == "__main__":
    with ThreadPoolExecutor(3) as pool:
        variants = ["environment", "provider", "compiler"] if os.name == "nt" else ["default"]
        assert all(list(pool.map(attempt, variants)))
