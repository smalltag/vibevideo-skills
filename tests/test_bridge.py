"""Exercise both wire protocols without accessing a real credential or endpoint."""

import io
import json
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from staging import bridge


CODE = "bvc_test_" + "x" * 43
KEY = "vvk_test_" + "y" * 43
CONNECT = {"name": "connect_account", "arguments": {"connection_code": CODE}}


class Store:
    key = None
    readonly = False

    def access(self, new_key=None):
        if new_key:
            if self.readonly:
                raise PermissionError("storage failure " + new_key)
            self.key = new_key
        return self.key


class Response(io.BytesIO):
    def __init__(self, body=None, status=200, session=None, sse=False):
        encoded = json.dumps(body).encode()
        if sse:
            encoded = b': ping\n\ndata: {"method":"notifications/progress"}\n\nevent: message\ndata: ' + encoded + b'\r\n\r\n'
        super().__init__(encoded)
        self.status = status
        self.headers = {"Mcp-Session-Id": session,
                        "Content-Type": "text/event-stream; charset=utf-8" if sse else "application/json"}

    def getheader(self, name, default=None):
        return self.headers.get(name, default)


class BridgeTests(unittest.TestCase):
    def setUp(self):
        self.store = Store()
        self.bridge = bridge.Bridge(self.store)
        mock = patch.object(bridge.http.client, "HTTPSConnection")
        self.connection = mock.start()
        self.addCleanup(mock.stop)
        self.http = self.connection.return_value
        self.exchange = Response({"error_code": 0, "data": {"api_key": KEY, "platform": "codex"}})

    @staticmethod
    def init():
        return [Response({"id": 1, "result": {"protocolVersion": "2025-06-18"}},
                         session="session1", sse=True), Response(status=202)]

    @staticmethod
    def result(data, error=False):
        return Response({"id": 2, "result": bridge.outcome(json.dumps(data), error)}, sse=True)

    def test_pair_once_and_restore(self):
        self.http.getresponse.side_effect = [
            self.exchange, *self.init(), self.result({"items": [{"url": "private-asset"}]}),
            *self.init(), Response({"id": 2, "result": {"tools": [{"name": "list_assets"}]}})]
        self.assertEqual(self.bridge.handle("tools/list", {}), {"tools": [bridge.CONNECT]})
        result = self.bridge.handle("tools/call", CONNECT)
        self.assertEqual(result, bridge.outcome("connected_read_verified"))
        self.assertEqual(self.store.key, KEY)
        self.assertTrue(self.bridge.changed)
        self.assertEqual([call.args[0] for call in self.connection.call_args_list],
                         ["staging.bollo.video"] + ["mcp.staging.bollo.video"] * 3)
        exchange, init, notification, check = [call.args for call in self.http.request.call_args_list]
        self.assertEqual(exchange[:2], ("POST", "/api/skills/connectionCodeExchange"))
        self.assertEqual(json.loads(exchange[2]), {"connection_code": CODE, "platform": "codex"})
        self.assertNotIn("Authorization", exchange[3])
        for method, path, data, headers in [init, notification, check]:
            self.assertEqual((method, path), ("POST", "/mcp"))
            self.assertEqual(headers["Authorization"], "Bearer " + KEY)
            self.assertNotIn(CODE.encode(), data)
        self.assertEqual(check[3]["Mcp-Session-Id"], "session1")
        self.assertEqual(json.loads(check[2]), {
            "jsonrpc": "2.0", "id": 2, "method": "tools/call",
            "params": {"name": "list_assets", "arguments": {"page": 1, "page_size": 1}},
        })
        other = bridge.Bridge(self.store)
        self.assertEqual([t["name"] for t in other.handle("tools/list", {})["tools"]],
                         ["connect_account", "list_assets"])
        self.store.key = "vvk_test_" + "z" * 43
        self.assertTrue(other.handle("tools/call", {"name": "list_assets"})["isError"])
        self.assertEqual(self.http.request.call_count, 7)

    def test_empty_items_are_valid(self):
        self.http.getresponse.side_effect = [self.exchange, *self.init(), self.result({"items": []})]
        self.assertFalse(self.bridge.handle("tools/call", CONNECT)["isError"])

    def test_no_false_positive_or_replay(self):
        for result in [self.result({}), self.result([], True), Response(status=403),
                       Response(status=401), TimeoutError(KEY)]:
            self.http.reset_mock()
            self.http.getresponse.side_effect = [
                Response({"error_code": 0, "data": {"platform": "codex", "api_key": KEY}}),
                *self.init(), result]
            response = self.bridge.handle("tools/call", CONNECT)
            self.assertTrue(response["isError"])
            self.assertIn("saved_but_unverified", str(response))
            self.assertNotIn(KEY, str(response))
            self.assertEqual(self.http.request.call_count, 4)

    def test_reject_unexpected_credentials_and_urls(self):
        for args in [{"connection_code": KEY}, {"connection_code": "bvc_live_" + "x" * 43},
                     {"connection_code": CODE, "url": "https://invalid.test/"}]:
            self.assertTrue(self.bridge.connect(args)["isError"])
        self.connection.assert_not_called()
        for result in [Response(status=307), Response(status=401), Response(status=429),
                       Response({"error_code": 0, "data": {"platform": "codex",
                                 "api_key": KEY.replace("test", "live")}})]:
            self.http.reset_mock()
            self.http.getresponse.return_value = result
            self.assertTrue(self.bridge.handle("tools/call", CONNECT)["isError"])
            self.assertEqual(self.http.request.call_count, 1)
            self.assertIsNone(self.store.key)

    def test_storage_denied_no_plaintext_fallback(self):
        self.store.readonly = True
        self.http.getresponse.return_value = self.exchange
        self.assertEqual(self.bridge.handle("tools/call", CONNECT), bridge.outcome("redeemed_but_not_saved", True))
        self.assertIsNone(self.store.key)
        self.assertEqual(self.http.request.call_count, 1)

    def test_unsupported_or_unavailable_store_does_not_redeem(self):
        for platform in ("linux", "darwin", "unsupported"):
            with patch.object(bridge.sys, "platform", platform), patch.object(
                    bridge.c, "CDLL", side_effect=OSError("unavailable")):
                client = bridge.Bridge(bridge.credential_store())
                self.assertEqual(client.handle("tools/list", {}), {"tools": [bridge.CONNECT]})
                self.assertEqual(client.handle("tools/call", CONNECT),
                                 bridge.outcome("keychain_unavailable", True))
        self.connection.assert_not_called()

    def test_linux_locked_or_missing_collection_does_not_redeem(self):
        for collection in (None, 1):
            with patch.object(bridge.sys, "platform", "linux"), patch.object(bridge.c, "CDLL") as loader:
                lib = loader.return_value
                lib.secret_service_get_sync.return_value = 42
                lib.secret_collection_for_alias_sync.return_value = collection
                lib.secret_collection_get_locked.return_value = 1
                client = bridge.Bridge(bridge.credential_store())
                self.assertEqual(client.handle("tools/call", CONNECT),
                                 bridge.outcome("keychain_unavailable", True))
                lib.secret_password_store_sync.assert_not_called()
                lib.g_object_unref.assert_called_with(42)
        self.connection.assert_not_called()

    def test_readback_failure_does_not_verify_or_retry(self):
        self.http.getresponse.return_value = self.exchange
        with patch.object(self.store, "access", return_value=None):
            self.assertEqual(self.bridge.handle("tools/call", CONNECT),
                             bridge.outcome("redeemed_but_not_saved", True))
        self.assertIsNone(self.bridge.remote)
        self.assertFalse(self.bridge.changed)
        self.assertEqual(self.http.request.call_count, 1)

    def test_stdio_no_credential_or_asset_output(self):
        requests = [
            {"id": 1, "method": "initialize"}, {"method": "notifications/initialized"},
            {"id": 2, "method": "tools/list"}, {"id": 3, "method": "tools/call", "params": CONNECT}]
        self.http.getresponse.side_effect = [
            self.exchange, *self.init(), self.result({"items": [{"name": "private-asset"}]})]
        output = io.StringIO()
        with patch.object(bridge.sys, "platform", "darwin"), patch.object(bridge.sys, "stdin") as stdin, \
                patch.object(bridge, "Keychain", return_value=self.store), redirect_stdout(output):
            stdin.buffer = [json.dumps(msg).encode() for msg in requests]
            bridge.main()
        for secret in (KEY, CODE, "private-asset"):
            self.assertNotIn(secret, output.getvalue())
        lines = [json.loads(line) for line in output.getvalue().splitlines()]
        self.assertEqual(lines[2]["result"], bridge.outcome("connected_read_verified"))
        self.assertEqual(lines[3]["method"], "notifications/tools/list_changed")
