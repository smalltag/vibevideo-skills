# Run with Windows PowerShell 5.1. Never contact the live API or read an existing account.
param([Parameter(Mandatory)][string]$PluginPath)
$ErrorActionPreference = 'Stop'
$plugin = (Resolve-Path -LiteralPath $PluginPath).Path
$name = Split-Path -Leaf $plugin
switch ($name) {
    'bollovideo' { $site = 'bollo.video'; $keyEnv = 'live'; $other = 'test'; $namespace = 'live' }
    'bollovideo-staging' { $site = 'staging.bollo.video'; $keyEnv = 'test'; $other = 'live'; $namespace = 'staging' }
    default { throw 'Unexpected plugin' }
}
$source = [IO.File]::ReadAllText((Join-Path $plugin 'bridge.cs'))
if (-not $source.Contains("video.bollo.$namespace.codex")) { throw 'Unexpected credential namespace' }
$tests = @'
public sealed class BridgeTests : BolloBridge
{
    static readonly string Token = "vvk_{env}_" + new string('y', 43);
    static readonly string CodeValue = "bvc_{env}_" + new string('x', 43);
    static readonly object Pair = new { name = "connect_account", arguments = new { connection_code = CodeValue } };
    string saved, failure;
    int requests;
    protected override string ReadKey() {
        if (failure == "denied") throw new Exception();
        return saved;
    }
    protected override void SaveKey(string value) {
        if (failure == "readonly") throw new Exception(value);
        if (failure != "lost") saved = value;
    }
    static void Check(bool ok, string label) { if (!ok) throw new Exception(label); }

    protected override Json Send(HttpWebRequest request, byte[] bytes, int? id)
    {
        requests++;
        Check(!request.AllowAutoRedirect && request.Method == "POST", "redirect or method");
        var raw = Encoding.UTF8.GetString(bytes);
        var body = (Json)json.DeserializeObject(raw);
        var auth = request.Headers["Authorization"];
        if (id == 0) {
            Check(request.RequestUri.AbsoluteUri == "https://{site}/api/skills/connectionCodeExchange", "exchange site");
            Check(auth == null && (string)body["connection_code"] == CodeValue && (string)body["platform"] == "codex", "exchange");
            var reply = new { error_code = 0, data = new { platform = "codex", api_key = failure == "foreign" ? Token.Replace("{env}", "{other}") : Token } };
            return ReadReply(failure == "redirect" ? 307 : 200, new StringReader(json.Serialize(reply)), "application/json", null, id);
        }
        Check(request.RequestUri.AbsoluteUri == "https://mcp.{site}/mcp", "MCP site");
        Check(!raw.Contains(CodeValue) && auth == "Bearer " + Token, "MCP auth");
        var method = (string)body["method"];
        if (method == "initialize")
            return ReadReply(200, new StringReader(json.Serialize(new { id, result = new { protocolVersion = "2025-06-18" } })),
                             "application/json", "session1", id);
        Check(request.Headers["Mcp-Session-Id"] == "session1" && request.Headers["MCP-Protocol-Version"] == "2025-06-18", "MCP session");
        if (method == "notifications/initialized") return ReadReply(202, null, null, null, id);
        object result;
        if (method == "tools/list") {
            result = new { tools = new[] { new { name = "connect_account" }, new { name = "list_assets" } } };
        } else {
            var call = (Json)body["params"];
            var args = (Json)call["arguments"];
            Check(method == "tools/call" && (string)call["name"] == "list_assets" && args.Count == 2 &&
                  (int)args["page"] == 1 && (int)args["page_size"] == 1, "single read");
            if (failure == "timeout") throw new Exception(Token);
            string text = "{\"items\":[\"private-asset\"]}";
            if (failure == "shape") text = "{}";
            if (failure == "forbidden") text = "vibevideo HTTP 403 " + Token;
            if (failure == "empty") text = "[]";
            if (failure == "echo") text = Token;
            result = new { isError = failure == "forbidden", content = new[] { new { type = "text", text } } };
        }
        var wire = ": ping\n\ndata: {\"method\":\"notifications/progress\"}\n\ndata: " +
                   json.Serialize(new { id, result }) + "\r\n\r\n";
        return ReadReply(200, new StringReader(wire), "text/event-stream; charset=utf-8", null, id);
    }

    string Call(string method, object args)
    {
        var output = new StringWriter();
        Serve(new StringReader(json.Serialize(new { id = "\u6d4b\u8bd5", method, @params = args })), output);
        var wire = output.ToString();
        Check(!wire.Contains(Token) && !wire.Contains(CodeValue) && !wire.Contains("private-asset"), "sensitive output");
        return wire;
    }

    public static void ProtocolTests()
    {
        var client = new BridgeTests();
        Check(client.Call("tools/list", null).Contains("connect_account") && client.requests == 0, "initial tools");
        var wire = client.Call("tools/call", Pair);
        Check(wire.Contains("connected_read_verified") && wire.Contains("notifications/tools/list_changed") &&
              client.saved == Token && client.requests == 4, "connect once");
        var restored = new BridgeTests { saved = client.saved };
        var tools = restored.Call("tools/list", null);
        Check(tools.Contains("connect_account") && tools.Contains("list_assets") && restored.requests == 3, "restore");
        restored.saved = Token.ToUpperInvariant();
        Check(restored.Call("tools/call", new { name = "list_assets" }).Contains("account_changed_reload_required") &&
              restored.requests == 3, "account change");
        client.failure = "echo";
        var query = new { name = "list_assets", arguments = new { page = 1, page_size = 1 } };
        Check(client.Call("tools/call", query).Contains("[redacted]"), "upstream echo");
        var invalid = new { name = "connect_account", arguments = new { connection_code = CodeValue, url = "https://invalid.test/" } };
        Check(client.Call("tools/call", invalid).Contains("invalid_connection_code") && client.requests == 5, "extra URL");
        var foreign = new { name = "connect_account", arguments = new { connection_code = CodeValue.Replace("{env}", "{other}") } };
        Check(client.Call("tools/call", foreign).Contains("invalid_connection_code") && client.requests == 5, "foreign code");
        foreach (var item in new[] {
            new { mode = "denied", result = "keychain_unavailable", count = 0 },
            new { mode = "foreign", result = "exchange_invalid_{namespace}_credential", count = 1 },
            new { mode = "redirect", result = "exchange_http_307", count = 1 },
            new { mode = "readonly", result = "redeemed_but_not_saved", count = 1 },
            new { mode = "lost", result = "redeemed_but_not_saved", count = 1 },
            new { mode = "forbidden", result = "saved_but_unverified_http_403", count = 4 },
            new { mode = "shape", result = "saved_but_unverified_asset_read_unverified", count = 4 },
            new { mode = "timeout", result = "saved_but_unverified", count = 4 },
            new { mode = "empty", result = "connected_read_verified", count = 4 }
        }) {
            var test = new BridgeTests { failure = item.mode };
            Check(test.Call("tools/call", Pair).Contains(item.result) && test.requests == item.count, item.mode);
        }
    }

    [DllImport("advapi32.dll", CharSet = CharSet.Unicode, ExactSpelling = true)]
    static extern bool CredDeleteW(string target, uint type, uint flags);

    public static void NativeCredentialTest()
    {
        string target = "video.bollo.test." + Guid.NewGuid().ToString("N");
        Check(ReadCredential(target) == null, "temporary target collision");
        WriteCredential(target, Token);
        try {
            Check(ReadCredential(target) == Token, "credential read");
            WriteCredential(target, Token.ToUpperInvariant());
            Check(ReadCredential(target) == Token.ToUpperInvariant(), "credential update");
        } finally { Check(CredDeleteW(target, 1, 0), "temporary credential cleanup"); }
    }
}
'@
$tests = $tests.Replace('{env}', $keyEnv).Replace('{other}', $other).Replace('{site}', $site).Replace('{namespace}', $namespace)
Add-Type -TypeDefinition ($source + $tests) -ReferencedAssemblies System.Web.Extensions.dll
[BridgeTests]::ProtocolTests()
[BridgeTests]::NativeCredentialTest()

# Keep the pipe open between requests, as Codex does. An EOF-only test can hide a deadlock.
$process = New-Object System.Diagnostics.Process
$process.StartInfo.FileName = $env:ComSpec
$process.StartInfo.Arguments = '/d /c bridge.cmd'
$process.StartInfo.WorkingDirectory = $plugin
$process.StartInfo.UseShellExecute = $false
$process.StartInfo.RedirectStandardInput = $true
$process.StartInfo.RedirectStandardOutput = $true
$process.StartInfo.RedirectStandardError = $true
$process.StartInfo.CreateNoWindow = $true
[void]$process.Start()
try {
    $process.StandardInput.NewLine = [string][char]10
    foreach ($method in @('initialize', 'ping')) {
        $process.StandardInput.WriteLine((@{ id = $method; method = $method } | ConvertTo-Json -Compress))
        $process.StandardInput.Flush()
        $pending = $process.StandardOutput.ReadLineAsync()
        if (-not $pending.Wait(15000)) { throw "Windows launcher timed out on $method" }
        $reply = $pending.Result | ConvertFrom-Json
        if ($reply.id -ne $method -or $null -eq $reply.result) { throw "Windows launcher failed on $method" }
        if ($method -eq 'initialize' -and $reply.result.serverInfo.name -ne "$name-local") {
            throw 'Unexpected server'
        }
    }
} finally {
    $process.StandardInput.Close()
    if (-not $process.WaitForExit(5000)) { $process.Kill() }
    $process.Dispose()
}
Write-Host 'Windows protocol, Credential Manager and persistent launcher tests passed.'
