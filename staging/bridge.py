"""Codex stdio adapter for the staging service. Python 3.9+, no external packages."""

import ctypes as c
import http.client
import json
import re
import sys


SITE = "staging.bollo.video"
MCP = "mcp.staging.bollo.video"
PROTOCOL = "2025-06-18"
CLIENT = {"name": "bollovideo-staging-local", "version": "1.0"}
CODE = r"^bvc_test_[A-Za-z0-9_-]{43}$"
KEY = r"vvk_test_[A-Za-z0-9_-]{43}"
CONNECT = {
    "name": "connect_account",
    "description": (
        "Connect this computer to BolloVideo staging only on the user's explicit request. "
        "Redeems a one-time code, replaces any existing Codex credential, saves it in "
        "the OS credential store and checks list_assets once. Do not repeat or print the code."
    ),
    "annotations": {"readOnlyHint": False, "destructiveHint": True, "idempotentHint": False},
    "inputSchema": {
        "type": "object", "required": ["connection_code"], "additionalProperties": False,
        "properties": {"connection_code": {"type": "string", "pattern": CODE}},
    },
}


class Failure(Exception):
    """Only fixed error labels, never credentials, response bodies or OS errors."""


class Keychain:
    # Use the Security framework directly. No password in argv, environment or files.
    service = b"video.bollo.staging.codex"
    account = b"bollovideo-staging-local"

    def __init__(self):
        self.sec = c.CDLL("/System/Library/Frameworks/Security.framework/Security")
        self.cf = c.CDLL("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation")
        self.cf.CFRelease.argtypes = [c.c_void_p]
        self.cf.CFRelease.restype = None

    def access(self, new_key=None):
        size, data, item = c.c_uint32(), c.c_void_p(), c.c_void_p()
        fields = (len(self.service), self.service, len(self.account), self.account)
        status = self.sec.SecKeychainFindGenericPassword(
            None, *fields, c.byref(size), c.byref(data), c.byref(item))
        if status == -25300:  # errSecItemNotFound
            if new_key is None:
                return None
            if self.sec.SecKeychainAddGenericPassword(
                    None, *fields, len(new_key), new_key.encode("ascii"), None):
                raise Failure("keychain_unavailable")
            return
        if status:
            raise Failure("keychain_unavailable")
        try:
            if new_key is None:
                return c.string_at(data, size.value).decode("ascii")
            if self.sec.SecKeychainItemModifyAttributesAndData(
                    item, None, len(new_key), new_key.encode("ascii")):
                raise Failure("keychain_unavailable")
        finally:
            self.sec.SecKeychainItemFreeContent(None, data)
            self.cf.CFRelease(item)


class SecretService:
    """Use libsecret directly, with no CLI dependency or secrets in argv or environment."""

    account = b"bollovideo-staging-local"

    def __init__(self):
        lib = self.lib = c.CDLL("libsecret-1.so.0")
        ptr, string, error = c.c_void_p, c.c_char_p, c.POINTER(c.c_void_p)
        # Only the fixed parameters of the variadic libsecret functions go in argtypes.
        for fn, result, arguments in (
            (lib.secret_service_get_sync, ptr, [c.c_int, ptr, error]),
            (lib.secret_collection_for_alias_sync, ptr, [ptr, string, c.c_int, ptr, error]),
            (lib.secret_collection_get_locked, c.c_int, [ptr]),
            (lib.secret_schema_new, ptr, [string, c.c_int]),
            (lib.secret_schema_unref, None, [ptr]),
            (lib.secret_password_lookup_sync, ptr, [ptr, ptr, error]),
            (lib.secret_password_store_sync, c.c_int, [ptr, string, string, string, ptr, error]),
            (lib.secret_password_free, None, [ptr]),
            (lib.g_error_free, None, [ptr]),
            (lib.g_object_unref, None, [ptr]),
        ):
            fn.restype, fn.argtypes = result, arguments

    def access(self, new_key=None):
        lib, error = self.lib, c.c_void_p()
        service = lib.secret_service_get_sync(0, None, c.byref(error))
        collection = schema = None
        try:
            if not service or error:
                raise Failure("keychain_unavailable")
            collection = lib.secret_collection_for_alias_sync(service, b"default", 0, None, c.byref(error))
            # A missing or locked collection is not the same as a first-time login.
            if error or not collection or lib.secret_collection_get_locked(collection):
                raise Failure("keychain_unavailable")
            schema = lib.secret_schema_new(b"video.bollo.staging.codex", 0, b"account", 0, None)
            if not schema:
                raise Failure("keychain_unavailable")
            fields = (b"account", self.account, None)
            if new_key is not None:
                saved = lib.secret_password_store_sync(
                    schema, None, b"BolloVideo staging (Codex)", new_key.encode("ascii"),
                    None, c.byref(error), *fields)
                if not saved or error:
                    raise Failure("keychain_unavailable")
                return
            data = lib.secret_password_lookup_sync(schema, None, c.byref(error), *fields)
            if error:
                raise Failure("keychain_unavailable")
            if data:
                try:
                    return c.string_at(data).decode("ascii")
                finally:
                    lib.secret_password_free(data)
        finally:
            if schema:
                lib.secret_schema_unref(schema)
            if collection:
                lib.g_object_unref(collection)
            if service:
                lib.g_object_unref(service)
            if error:
                lib.g_error_free(error)


class UnavailableStore:
    def access(self, new_key=None):
        raise Failure("keychain_unavailable")


def credential_store():
    try:
        if sys.platform == "darwin":
            return Keychain()
        if sys.platform == "linux":
            return SecretService()
    except (AttributeError, OSError):
        pass  # Keep connection diagnostics available even if the OS library is missing.
    return UnavailableStore()


def read_rpc(response, request_id):
    if response.getheader("Content-Type", "").split(";")[0].strip() == "text/event-stream":
        lines = []
        for raw in response:
            line = raw.decode().rstrip("\r\n")
            if line.startswith("data:"):
                lines.append(line[5:].lstrip())
            elif not line and lines:
                message = json.loads("\n".join(lines))
                lines.clear()
                if message.get("id") == request_id:
                    return message
        raise Failure("incomplete_response")
    return json.load(response)


def post(host, path, body, headers, timeout=12):
    # Deliberately never follow redirects. Neither the host nor headers come from tool inputs.
    conn = http.client.HTTPSConnection(host, timeout=timeout)
    try:
        conn.request("POST", path, json.dumps(body).encode(),
                     {"Content-Type": "application/json", **headers})
        with conn.getresponse() as response:
            if not 200 <= response.status < 300:
                raise Failure("http_%d" % response.status)
            if host == SITE:
                return json.load(response)
            if "id" not in body:
                return None, None
            return read_rpc(response, body["id"]), response.getheader("Mcp-Session-Id")
    finally:
        conn.close()


class Remote:
    def __init__(self, key):
        if not isinstance(key, str) or not re.fullmatch(KEY, key):
            raise Failure("invalid_staging_credential")
        self.headers = {"Authorization": "Bearer " + key,
                        "Accept": "application/json, text/event-stream"}
        self.seq = 0
        self.ready = False

    def request(self, method, params):
        self.seq += 1
        body = {"jsonrpc": "2.0", "id": self.seq, "method": method, "params": params}
        message, session = post(MCP, "/mcp", body, self.headers, 45 if method == "tools/call" else 5)
        if message.get("id") != self.seq or not isinstance(message.get("result"), dict):
            raise Failure("remote_request_failed")
        if method == "initialize":
            if session:
                self.headers["Mcp-Session-Id"] = session
            self.headers["MCP-Protocol-Version"] = message["result"]["protocolVersion"]
        return message["result"]

    def matches(self, saved):
        return isinstance(saved, str) and self.headers["Authorization"] == "Bearer " + saved

    def rpc(self, method, params):
        try:
            if not self.ready:
                self.request("initialize", {"protocolVersion": PROTOCOL,
                                            "capabilities": {}, "clientInfo": CLIENT})
                post(MCP, "/mcp", {"jsonrpc": "2.0", "method": "notifications/initialized"},
                     self.headers, 5)
                self.ready = True
            return self.request(method, params)
        except Exception:
            # Reinitialize on the next user request. Never replay a tool call.
            self.ready = False
            self.headers.pop("Mcp-Session-Id", None)
            self.headers.pop("MCP-Protocol-Version", None)
            raise


def outcome(label, error=False):
    return {"content": [{"type": "text", "text": label}], "isError": error}


def verify(remote):
    result = remote.rpc("tools/call", {"name": "list_assets",
                                       "arguments": {"page": 1, "page_size": 1}})
    for block in result.get("content", []):
        if block.get("type") != "text":
            continue
        if result.get("isError"):
            status = re.match(r"vibevideo HTTP (401|403|429) ", block["text"])
            if status:
                raise Failure("http_" + status[1])
            continue
        data = json.loads(block["text"])
        if isinstance(data, list) or (isinstance(data, dict) and isinstance(data.get("items"), list)):
            return outcome("connected_read_verified")
    raise Failure("asset_read_unverified")


class Bridge:
    def __init__(self, store):
        self.store = store
        self.remote = None
        self.changed = False

    def connect(self, args):
        code = args.get("connection_code")
        if set(args) != {"connection_code"} or not isinstance(code, str) or not re.fullmatch(CODE, code):
            return outcome("invalid_connection_code", True)
        try:
            self.store.access()  # Check the OS store before consuming a code.
        except Exception:
            return outcome("keychain_unavailable", True)
        try:
            reply = post(SITE, "/api/skills/connectionCodeExchange",
                         {"platform": "codex", "connection_code": code}, {})
            data = reply["data"]
            if reply.get("error_code") != 0 or data["platform"] != "codex":
                raise Failure("invalid_exchange")
            remote = Remote(data["api_key"])
        except Failure as exc:
            return outcome("exchange_" + str(exc), True)
        except Exception:
            return outcome("exchange_failed", True)
        self.remote = None
        try:
            self.store.access(data["api_key"])
            if not remote.matches(self.store.access()):
                return outcome("redeemed_but_not_saved", True)
        except Exception:
            return outcome("redeemed_but_not_saved", True)
        self.remote = remote
        self.changed = True
        try:
            return verify(remote)
        except Failure as exc:
            return outcome("saved_but_unverified_" + str(exc), True)
        except Exception:
            return outcome("saved_but_unverified", True)

    def handle(self, method, params):
        if method == "initialize":
            return {"protocolVersion": PROTOCOL, "serverInfo": CLIENT,
                    "capabilities": {"tools": {"listChanged": True}}}
        if method == "ping":
            return {}
        if method == "tools/list":
            try:
                key = self.store.access()
                if not self.remote and key:
                    self.remote = Remote(key)
                if self.remote and not self.remote.matches(key):
                    return {"tools": [CONNECT]}
                if self.remote:
                    result = self.remote.rpc(method, params)
                    tools = [t for t in result["tools"] if t["name"] != CONNECT["name"]]
                    if not params.get("cursor"):
                        tools.insert(0, CONNECT)
                    return {**result, "tools": tools}
            except Exception:
                pass  # A stale key or network outage must not hide the reconnect action.
            return {"tools": [CONNECT]}
        if method == "tools/call":
            if params.get("name") == CONNECT["name"]:
                return self.connect(params.get("arguments", {}))
            if self.remote:
                # Another Codex process may have re-paired a different account.
                if not self.remote.matches(self.store.access()):
                    return outcome("account_changed_reload_required", True)
                return self.remote.rpc(method, params)
            return outcome("connection_required", True)
        raise Failure("unsupported_method")


def emit(message):
    line = json.dumps({"jsonrpc": "2.0", **message}, separators=(",", ":"))
    # Protect against an upstream error echoing an Authorization header.
    print(re.sub(r"(?:vvk_(?:test|live)|bvc_test)_[A-Za-z0-9_-]{43}", "[redacted]", line),
          flush=True)


def main():
    bridge = Bridge(credential_store())
    for line in sys.stdin.buffer:
        request_id = None
        try:
            request = json.loads(line)
            if "id" not in request:
                continue
            request_id = request["id"]
            result = bridge.handle(request["method"], request.get("params", {}))
            emit({"id": request_id, "result": result})
            if bridge.changed:
                bridge.changed = False
                emit({"method": "notifications/tools/list_changed"})
        except Exception:
            emit({"id": request_id, "error": {"code": -32603, "message": "Request failed"}})


if __name__ == "__main__":
    main()
