// Built in memory by Windows PowerShell 5.1 using only .NET Framework libraries.
using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Net;
using System.Runtime.InteropServices;
using System.Text;
using System.Text.RegularExpressions;
using System.Web.Script.Serialization;
using Json = System.Collections.Generic.Dictionary<string, object>;

public class BolloBridge
{
    const string Account = "bollovideo-staging-local";
    const string Target = "video.bollo.staging.codex";
    const string Protocol = "2025-06-18";
    const string Code = "bvc_test_[A-Za-z0-9_-]{43}";
    static readonly object Client = new { name = Account, version = "1.0" };
    static readonly object ConnectTool = new {
        name = "connect_account",
        description = "Only on explicit request, redeem one BolloVideo staging code, replace the Codex credential in Windows Credential Manager and verify list_assets once. Never repeat or print the code.",
        annotations = new { readOnlyHint = false, destructiveHint = true, idempotentHint = false },
        inputSchema = new {
            type = "object", required = new[] { "connection_code" }, additionalProperties = false,
            properties = new { connection_code = new { type = "string", pattern = "^" + Code + "$" } }
        }
    };

    // Never send exception details or remote response bodies to the client.
    protected sealed class Failure : Exception { public Failure(string label) : base(label) {} }

    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
    struct Credential
    {
        public uint Flags, Type;
        public string TargetName, Comment;
        public System.Runtime.InteropServices.ComTypes.FILETIME LastWritten;
        public int BlobSize;
        public IntPtr Blob;
        public uint Persist, AttributeCount;
        public IntPtr Attributes;
        public string TargetAlias, UserName;
    }

    [DllImport("advapi32.dll", CharSet = CharSet.Unicode, ExactSpelling = true, SetLastError = true)]
    static extern bool CredReadW(string target, uint type, uint flags, out IntPtr result);
    [DllImport("advapi32.dll", ExactSpelling = true, SetLastError = true)]
    static extern bool CredWriteW(ref Credential credential, uint flags);
    [DllImport("advapi32.dll")]
    static extern void CredFree(IntPtr buffer);

    protected virtual string ReadKey() { return ReadCredential(Target); }
    protected virtual void SaveKey(string value) { WriteCredential(Target, value); }

    protected static string ReadCredential(string target)
    {
        IntPtr buffer;
        if (!CredReadW(target, 1, 0, out buffer)) {
            if (Marshal.GetLastWin32Error() == 1168) return null; // ERROR_NOT_FOUND
            throw new Failure("keychain_unavailable");
        }
        try {
            var item = (Credential)Marshal.PtrToStructure(buffer, typeof(Credential));
            return Marshal.PtrToStringUni(item.Blob, item.BlobSize / 2);
        } finally { CredFree(buffer); }
    }

    protected static void WriteCredential(string target, string value)
    {
        // Generic credential, persistent for the signed-in user on this machine.
        var item = new Credential { Type = 1, Persist = 2, TargetName = target, UserName = Account,
                                    BlobSize = value.Length * 2, Blob = Marshal.StringToCoTaskMemUni(value) };
        try {
            if (!CredWriteW(ref item, 0)) throw new Failure("keychain_unavailable");
        } finally { Marshal.ZeroFreeCoTaskMemUnicode(item.Blob); }
    }

    protected readonly JavaScriptSerializer json = new JavaScriptSerializer { MaxJsonLength = 16777216 };
    string key, session, version;
    int sequence;
    bool changed;

    static object Get(Json obj, string name)
    {
        object value;
        return obj != null && obj.TryGetValue(name, out value) ? value : null;
    }

    protected Json ReadReply(int status, TextReader reader, string contentType, string sid, int? id)
    {
        if (status < 200 || status >= 300) throw new Failure("http_" + status);
        if (!id.HasValue) return null; // notifications/initialized
        if (id == 0) return (Json)json.DeserializeObject(reader.ReadToEnd()); // code exchange
        if (version == null) session = sid;
        if (contentType.Split(';')[0].Trim() != "text/event-stream")
            return (Json)json.DeserializeObject(reader.ReadToEnd());

        string line;
        var data = new StringBuilder();
        while ((line = reader.ReadLine()) != null) {
            if (line.StartsWith("data:", StringComparison.Ordinal))
                data.AppendLine(line.Substring(5).TrimStart());
            if (line.Length != 0 || data.Length == 0) continue;
            var message = (Json)json.DeserializeObject(data.ToString());
            data.Clear();
            if (Equals(Get(message, "id"), id.Value)) return message;
        }
        throw new Failure("incomplete_response");
    }

    protected virtual Json Send(HttpWebRequest request, byte[] payload, int? id)
    {
        HttpWebResponse response;
        try {
            using (var stream = request.GetRequestStream()) stream.Write(payload, 0, payload.Length);
            response = (HttpWebResponse)request.GetResponse();
        } catch (WebException error) {
            response = error.Response as HttpWebResponse;
            if (response == null) throw;
        }
        using (response)
        using (var reader = new StreamReader(response.GetResponseStream(), Encoding.UTF8))
            return ReadReply((int)response.StatusCode, reader, response.ContentType,
                             response.Headers["Mcp-Session-Id"], id);
    }

    Json Post(object body, int? id, int seconds)
    {
        var request = WebRequest.CreateHttp(id == 0
            ? "https://staging.bollo.video/api/skills/connectionCodeExchange"
            : "https://mcp.staging.bollo.video/mcp");
        request.Method = "POST";
        request.ContentType = "application/json";
        request.AllowAutoRedirect = false;
        request.KeepAlive = false;
        request.Timeout = request.ReadWriteTimeout = seconds * 1000;
        if (id != 0) {
            request.Accept = "application/json, text/event-stream";
            request.Headers["Authorization"] = "Bearer " + key;
            if (session != null) request.Headers["Mcp-Session-Id"] = session;
            if (version != null) request.Headers["MCP-Protocol-Version"] = version;
        }
        var payload = Encoding.UTF8.GetBytes(json.Serialize(body));
        request.ContentLength = payload.Length;
        return Send(request, payload, id);
    }

    Json Request(string method, object args)
    {
        var id = ++sequence;
        var message = Post(new { jsonrpc = "2.0", id, method, @params = args }, id,
                           method == "tools/call" ? 45 : 5);
        var result = Get(message, "result") as Json;
        if (!Equals(Get(message, "id"), id) || result == null) throw new Failure("remote_request_failed");
        return result;
    }

    Json Rpc(string method, object args)
    {
        try {
            if (version == null) {
                var init = Request("initialize", new { protocolVersion = Protocol, capabilities = new Json(), clientInfo = Client });
                version = (string)init["protocolVersion"];
                Post(new { jsonrpc = "2.0", method = "notifications/initialized" }, null, 5);
            }
            return Request(method, args);
        } catch {
            // Reinitialize on the next request. Never replay a tool call.
            version = session = null;
            throw;
        }
    }

    static object Outcome(string label, bool error = true)
    {
        return new { isError = error, content = new[] { new { type = "text", text = label } } };
    }

    object Verify()
    {
        var result = Rpc("tools/call", new { name = "list_assets", arguments = new { page = 1, page_size = 1 } });
        foreach (Json block in (IList)result["content"]) {
            if (!Equals(Get(block, "type"), "text")) continue;
            var text = (string)block["text"];
            if (Equals(Get(result, "isError"), true)) {
                var match = Regex.Match(text, @"^vibevideo HTTP (401|403|429) ");
                if (match.Success) throw new Failure("http_" + match.Groups[1].Value);
                continue;
            }
            var data = json.DeserializeObject(text);
            if (data is IList || Get(data as Json, "items") is IList)
                return Outcome("connected_read_verified", false);
        }
        throw new Failure("asset_read_unverified");
    }

    static bool ValidKey(string value)
    {
        return value != null && Regex.IsMatch(value, @"\Avvk_test_[A-Za-z0-9_-]{43}\z");
    }

    object Connect(Json args)
    {
        var code = Get(args, "connection_code") as string;
        if (code == null || args.Count != 1 || !Regex.IsMatch(code, @"\A" + Code + @"\z"))
            return Outcome("invalid_connection_code");
        try { ReadKey(); }
        catch { return Outcome("keychain_unavailable"); }

        string received;
        try {
            var reply = Post(new { platform = "codex", connection_code = code }, 0, 12);
            var data = Get(reply, "data") as Json;
            if (!Equals(Get(reply, "error_code"), 0) || !Equals(Get(data, "platform"), "codex"))
                throw new Failure("invalid_exchange");
            received = Get(data, "api_key") as string;
            if (!ValidKey(received)) throw new Failure("invalid_staging_credential");
        } catch (Failure e) { return Outcome("exchange_" + e.Message); }
        catch { return Outcome("exchange_failed"); }

        key = session = version = null;
        try {
            SaveKey(received);
            if (ReadKey() != received) return Outcome("redeemed_but_not_saved");
        } catch { return Outcome("redeemed_but_not_saved"); }
        key = received;
        changed = true;
        try { return Verify(); }
        catch (Failure e) { return Outcome("saved_but_unverified_" + e.Message); }
        catch { return Outcome("saved_but_unverified"); }
    }

    object Handle(string method, Json args)
    {
        switch (method) {
        case "initialize":
            return new { protocolVersion = Protocol, serverInfo = Client,
                         capabilities = new { tools = new { listChanged = true } } };
        case "ping": return new Json();
        case "tools/list":
            try {
                var saved = ReadKey();
                if (key == null && ValidKey(saved)) key = saved;
                if (key != null && key == saved) {
                    var result = Rpc(method, args);
                    var tools = new List<object>();
                    if (Get(args, "cursor") == null) tools.Add(ConnectTool);
                    foreach (Json tool in (IList)result["tools"])
                        if (!Equals(Get(tool, "name"), "connect_account")) tools.Add(tool);
                    result["tools"] = tools;
                    return result;
                }
            } catch { /* Always allow explicit reconnection. */ }
            return new { tools = new[] { ConnectTool } };
        case "tools/call":
            if (Equals(Get(args, "name"), "connect_account")) return Connect(Get(args, "arguments") as Json);
            if (key == null) return Outcome("connection_required");
            if (key != ReadKey()) return Outcome("account_changed_reload_required");
            return Rpc(method, args);
        default: throw new Failure("unsupported_method");
        }
    }

    public void Serve(TextReader input, TextWriter output)
    {
        string line;
        while ((line = input.ReadLine()) != null) {
            object id = null;
            string reply;
            try {
                var request = (Json)json.DeserializeObject(line);
                if (!request.TryGetValue("id", out id)) continue;
                var result = Handle((string)request["method"], Get(request, "params") as Json ?? new Json());
                reply = json.Serialize(new { jsonrpc = "2.0", id, result });
            } catch {
                reply = json.Serialize(new { jsonrpc = "2.0", id, error = new { code = -32603, message = "Request failed" } });
            }
            output.WriteLine(Regex.Replace(reply, @"(?:vvk_(?:test|live)|bvc_test)_[A-Za-z0-9_-]{43}", "[redacted]"));
            if (changed) {
                changed = false;
                output.WriteLine(json.Serialize(new { jsonrpc = "2.0", method = "notifications/tools/list_changed" }));
            }
            output.Flush();
        }
    }

    public static void Run()
    {
        // Keep the OS choice (zero) on current systems. Older .NET versions default to TLS 1.0.
        var protocols = ServicePointManager.SecurityProtocol;
        if (protocols != 0 && (protocols & SecurityProtocolType.Tls12) == 0)
            ServicePointManager.SecurityProtocol = SecurityProtocolType.Tls12;
        var utf8 = new UTF8Encoding(false);
        using (var input = new StreamReader(Console.OpenStandardInput(), utf8))
        using (var output = new StreamWriter(Console.OpenStandardOutput(), utf8))
            new BolloBridge().Serve(input, output);
    }
}
