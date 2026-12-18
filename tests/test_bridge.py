"""Exercise both wire protocols without accessing a real credential or endpoint."""

import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path
from shutil import copy2, copytree
from contextlib import redirect_stdout
from unittest.mock import patch

from plugins.bollovideo import bridge
from scripts.package import ROOT
from scripts.publish_check import prepare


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
    client = bridge
    env, other_env = "live", "test"
    site = "bollo.video"

    def setUp(self):
        self.code = f"bvc_{self.env}_" + "x" * 43
        self.key = f"vvk_{self.env}_" + "y" * 43
        self.connect = {"name": "connect_account", "arguments": {"connection_code": self.code}}
        self.store = Store()
        self.bridge = self.client.Bridge(self.store)
        mock = patch.object(self.client.http.client, "HTTPSConnection")
        self.connection = mock.start()
        self.addCleanup(mock.stop)
        self.http = self.connection.return_value
        self.exchange = Response({"error_code": 0, "data": {"api_key": self.key, "platform": "codex"}})

    @staticmethod
    def init():
        return [Response({"id": 1, "result": {"protocolVersion": "2025-06-18"}},
                         session="session1", sse=True), Response(status=202)]

    def result(self, data, error=False):
        return Response({"id": 2, "result": self.client.outcome(json.dumps(data), error)}, sse=True)

    def test_pair_once_and_restore(self):
        self.http.getresponse.side_effect = [
            self.exchange, *self.init(), self.result({"items": [{"url": "private-asset"}]}),
            *self.init(), Response({"id": 2, "result": {"tools": [{"name": "list_assets"}]}})]
        self.assertEqual(self.bridge.handle("tools/list", {}), {"tools": [self.client.CONNECT]})
        result = self.bridge.handle("tools/call", self.connect)
        self.assertEqual(result, self.client.outcome("connected_read_verified"))
        self.assertEqual(self.store.key, self.key)
        self.assertTrue(self.bridge.changed)
        self.assertEqual([call.args[0] for call in self.connection.call_args_list],
                         [self.site] + ["mcp." + self.site] * 3)
        exchange, init, notification, check = [call.args for call in self.http.request.call_args_list]
        self.assertEqual(exchange[:2], ("POST", "/api/skills/connectionCodeExchange"))
        self.assertEqual(json.loads(exchange[2]), {"connection_code": self.code, "platform": "codex"})
        self.assertNotIn("Authorization", exchange[3])
        for method, path, data, headers in [init, notification, check]:
            self.assertEqual((method, path), ("POST", "/mcp"))
            self.assertEqual(headers["Authorization"], "Bearer " + self.key)
            self.assertNotIn(self.code.encode(), data)
        self.assertEqual(check[3]["Mcp-Session-Id"], "session1")
        self.assertEqual(json.loads(check[2]), {
            "jsonrpc": "2.0", "id": 2, "method": "tools/call",
            "params": {"name": "list_assets", "arguments": {"page": 1, "page_size": 1}},
        })
        other = self.client.Bridge(self.store)
        self.assertEqual([t["name"] for t in other.handle("tools/list", {})["tools"]],
                         ["connect_account", "list_assets"])
        self.store.key = f"vvk_{self.env}_" + "z" * 43
        self.assertTrue(other.handle("tools/call", {"name": "list_assets"})["isError"])
        self.assertEqual(self.http.request.call_count, 7)

    def test_empty_items_are_valid(self):
        self.http.getresponse.side_effect = [self.exchange, *self.init(), self.result({"items": []})]
        self.assertFalse(self.bridge.handle("tools/call", self.connect)["isError"])

    def test_no_false_positive_or_replay(self):
        for result in [self.result({}), self.result([], True), Response(status=403),
                       Response(status=401), TimeoutError(self.key)]:
            self.http.reset_mock()
            self.http.getresponse.side_effect = [
                Response({"error_code": 0, "data": {"platform": "codex", "api_key": self.key}}),
                *self.init(), result]
            response = self.bridge.handle("tools/call", self.connect)
            self.assertTrue(response["isError"])
            self.assertIn("saved_but_unverified", str(response))
            self.assertNotIn(self.key, str(response))
            self.assertEqual(self.http.request.call_count, 4)

    def test_reject_unexpected_credentials_and_urls(self):
        for args in [{"connection_code": self.key}, {"connection_code": f"bvc_{self.other_env}_" + "x" * 43},
                     {"connection_code": self.code, "url": "https://invalid.test/"}]:
            self.assertTrue(self.bridge.connect(args)["isError"])
        self.connection.assert_not_called()
        for result in [Response(status=307), Response(status=401), Response(status=429),
                       Response({"error_code": 0, "data": {"platform": "codex",
                                 "api_key": self.key.replace(self.env, self.other_env)}})]:
            self.http.reset_mock()
            self.http.getresponse.return_value = result
            self.assertTrue(self.bridge.handle("tools/call", self.connect)["isError"])
            self.assertEqual(self.http.request.call_count, 1)
            self.assertIsNone(self.store.key)

    def test_storage_denied_no_plaintext_fallback(self):
        self.store.readonly = True
        self.http.getresponse.return_value = self.exchange
        self.assertEqual(self.bridge.handle("tools/call", self.connect), self.client.outcome("redeemed_but_not_saved", True))
        self.assertIsNone(self.store.key)
        self.assertEqual(self.http.request.call_count, 1)

    def test_unsupported_or_unavailable_store_does_not_redeem(self):
        for platform in ("linux", "darwin", "unsupported"):
            with patch.object(self.client.sys, "platform", platform), patch.object(
                    self.client.c, "CDLL", side_effect=OSError("unavailable")):
                client = self.client.Bridge(self.client.credential_store())
                self.assertEqual(client.handle("tools/list", {}), {"tools": [self.client.CONNECT]})
                self.assertEqual(client.handle("tools/call", self.connect),
                                 self.client.outcome("keychain_unavailable", True))
        self.connection.assert_not_called()

    def test_linux_locked_or_missing_collection_does_not_redeem(self):
        for collection in (None, 1):
            with patch.object(self.client.sys, "platform", "linux"), patch.object(self.client.c, "CDLL") as loader:
                lib = loader.return_value
                lib.secret_service_get_sync.return_value = 42
                lib.secret_collection_for_alias_sync.return_value = collection
                lib.secret_collection_get_locked.return_value = 1
                client = self.client.Bridge(self.client.credential_store())
                self.assertEqual(client.handle("tools/call", self.connect),
                                 self.client.outcome("keychain_unavailable", True))
                lib.secret_password_store_sync.assert_not_called()
                lib.g_object_unref.assert_called_with(42)
        self.connection.assert_not_called()

    def test_readback_failure_does_not_verify_or_retry(self):
        self.http.getresponse.return_value = self.exchange
        with patch.object(self.store, "access", return_value=None):
            self.assertEqual(self.bridge.handle("tools/call", self.connect),
                             self.client.outcome("redeemed_but_not_saved", True))
        self.assertIsNone(self.bridge.remote)
        self.assertFalse(self.bridge.changed)
        self.assertEqual(self.http.request.call_count, 1)

    def test_stdio_no_credential_or_asset_output(self):
        requests = [
            {"id": 1, "method": "initialize"}, {"method": "notifications/initialized"},
            {"id": 2, "method": "tools/list"}, {"id": 3, "method": "tools/call", "params": self.connect}]
        self.http.getresponse.side_effect = [
            self.exchange, *self.init(), self.result({"items": [{"name": "private-asset"}]})]
        output = io.StringIO()
        with patch.object(self.client.sys, "platform", "darwin"), patch.object(self.client.sys, "stdin") as stdin, \
                patch.object(self.client, "Keychain", return_value=self.store), redirect_stdout(output):
            stdin.buffer = [json.dumps(msg).encode() for msg in requests]
            self.client.main()
        for secret in (self.key, self.code, "private-asset"):
            self.assertNotIn(secret, output.getvalue())
        lines = [json.loads(line) for line in output.getvalue().splitlines()]
        self.assertEqual(lines[2]["result"], self.client.outcome("connected_read_verified"))
        self.assertEqual(lines[3]["method"], "notifications/tools/list_changed")


class StagingBridgeTests(BridgeTests):
    env, other_env = "test", "live"
    site = "staging.bollo.video"

    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        root = Path(tmp.name)
        for folder in (".agents", ".claude-plugin", "plugins"):
            copytree(ROOT / folder, root / folder)
        for name in ("INSTALL.md", "OFFLINE.md", "install.json"):
            copy2(ROOT / name, root / name)
        path = prepare(root, "staging") / "git/plugins/bollovideo-staging/bridge.py"
        spec = importlib.util.spec_from_file_location("staging_bridge", path)
        cls.client = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.client)
