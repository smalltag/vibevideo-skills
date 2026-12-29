import hashlib
import tempfile
import unittest
from pathlib import Path
from shutil import copy2, copytree
from zipfile import ZipFile

from scripts.package import ROOT, read_json
from scripts.release import CODEX_RUNTIME, release
from scripts.publish_check import prepare


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        for folder in (".agents", ".claude-plugin", "plugins"):
            copytree(ROOT / folder, self.root / folder, symlinks=True)
        copy2(ROOT / "OFFLINE.md", self.root / "OFFLINE.md")

    def test_offline_bundle_is_complete_and_reproducible(self):
        (self.root / "plugins/bollovideo/.env").write_text("local")
        bundle = release(self.root)
        digest = hashlib.sha256(bundle.read_bytes()).hexdigest()
        self.assertEqual(digest, hashlib.sha256(release(self.root).read_bytes()).hexdigest())
        self.assertIn(digest, (bundle.parent / "README.md").read_text())
        self.assertEqual((bundle.parent / "SHA256SUMS").read_text(), f"{digest}  {bundle.name}\n")
        with ZipFile(bundle) as archive:
            self.assertIsNone(archive.testzip())
            names = [n.split("/", 1)[1] for n in archive.namelist()]
            self.assertIn("README.md", names)
            for name in CODEX_RUNTIME:
                self.assertIn(f"plugins/bollovideo/{name}", names)
            launcher = archive.getinfo(f"{bundle.stem}/plugins/bollovideo/bridge")
            self.assertEqual(launcher.external_attr >> 16, 0o100755)
            self.assertIn(".agents/plugins/marketplace.json", names)
            self.assertIn(".claude-plugin/marketplace.json", names)
            self.assertIn("plugins/bollovideo/.mcp.json", names)
            self.assertIn("plugins/bollovideo/skills/bollovideo/references/connection.md", names)
            self.assertEqual(sum(n.endswith(".zip") for n in names), 2)
            self.assertFalse(any(n.endswith(".env") for n in names))

    def test_guide_matches_bundle_and_is_copied_verbatim(self):
        for name in ("INSTALL.md", "install.json"):
            copy2(ROOT / name, self.root / name)
        folder = prepare(self.root)
        self.assertEqual((folder / "skills.md").read_bytes(), (ROOT / "INSTALL.md").read_bytes())
        self.assertEqual((folder / "install.json").read_bytes(), (ROOT / "install.json").read_bytes())
        (self.root / "OFFLINE.md").write_text("changed")
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            prepare(self.root)

    def test_staging_git_and_storage_match(self):
        for name in ("INSTALL.md", "install.json"):
            copy2(ROOT / name, self.root / name)
        (self.root / "plugins/bollovideo/.env").write_text("private")
        output = prepare(self.root, "staging")
        git, storage = output / "git", output / "storage"
        guide = (storage / "skills.md").read_text()
        self.assertEqual(guide, (git / "INSTALL.md").read_text())
        self.assertFalse(list(git.rglob(".env")))
        for value in ("--ref staging", ".git#staging", "https://staging.bollo.video",
                      "VIBEVIDEO_STAGING_API_KEY", "bollovideo-staging@bollovideo-staging",
                      "bollo-staging.jiangsu-10.zos.ctyun.cn"):
            self.assertIn(value, guide)
        plugin = git / "plugins/bollovideo-staging"
        for name in ("bridge", "bridge.cmd"):
            self.assertEqual((plugin / name).read_bytes(), (ROOT / "plugins/bollovideo" / name).read_bytes())
        for name in ("bridge.py", "bridge.cs"):
            self.assertIn("video.bollo.staging.codex", (plugin / name).read_text())
            self.assertIn("video.bollo.live.codex", (ROOT / "plugins/bollovideo" / name).read_text())
        self.assertTrue((plugin / "bridge").stat().st_mode & 0o111)
        for system in ("Windows", "macOS", "Linux"):
            self.assertIn(system, guide)
            self.assertIn(system, (git / "OFFLINE.md").read_text())
        self.assertIn("connect_account", guide)
        self.assertIn("[连接 BolloVideo 测试版账号](https://staging.bollo.video/zh/skills/authorize?platform=codex)", guide)
        self.assertIn("connection_code", (plugin / "skills/bollovideo-staging/references/connection.md").read_text())
        self.assertEqual(read_json(plugin / ".codex-plugin/plugin.json")["mcpServers"], "./.codex-mcp.json")
        self.assertEqual(read_json(git / ".agents/plugins/marketplace.json")["plugins"][0]["policy"]["authentication"], "ON_USE")
        bundle = next(storage.glob("*.zip"))
        self.assertIn(hashlib.sha256(bundle.read_bytes()).hexdigest(), guide)
        with ZipFile(bundle) as archive:
            entry = archive.getinfo(f"{bundle.stem}/plugins/bollovideo-staging/bridge")
            self.assertEqual(entry.external_attr >> 16, 0o100755)
            for path in (git / "plugins").rglob("*"):
                if path.is_file():
                    key = f"{bundle.stem}/{path.relative_to(git).as_posix()}"
                    self.assertEqual(archive.read(key), path.read_bytes())
        self.assertIn("https://mcp.staging.bollo.video/mcp",
                      (git / "plugins/bollovideo-staging/.mcp.json").read_text())
        self.assertNotIn("staging", (self.root / "plugins/bollovideo/.mcp.json").read_text())

    def test_refuses_linked_launchers(self):
        launcher = self.root / "plugins/bollovideo/bridge.cmd"
        launcher.unlink()
        launcher.symlink_to(ROOT / "plugins/bollovideo/bridge.cmd")
        for env in ("production", "staging"):
            with self.subTest(env=env), self.assertRaisesRegex(ValueError, "linked|symlinks"):
                prepare(self.root, env)

    def test_rejects_wrong_credential_namespace(self):
        for name in ("INSTALL.md", "install.json"):
            copy2(ROOT / name, self.root / name)
        file = self.root / "plugins/bollovideo/bridge.cs"
        file.write_text(file.read_text().replace("video.bollo.live.codex", "video.bollo.staging.codex"))
        with self.assertRaisesRegex(ValueError, "pairing configuration"):
            prepare(self.root)

    def test_connection_instructions_agree(self):
        ref = (ROOT / "plugins/bollovideo/skills/bollovideo/references/connection.md").read_text()
        note = ref[ref.index("## Codex 一次性连接"):ref.index("## 其他客户端")].strip()
        self.assertIn("请用户[连接 BolloVideo账号](https://bollo.video/zh/skills/authorize?platform=codex)", note)
        self.assertIn(note, (ROOT / "OFFLINE.md").read_text())
        self.assertIn("#" + note, (ROOT / "INSTALL.md").read_text())

    def test_production_rejects_staging_branch(self):
        for name in ("INSTALL.md", "install.json"):
            copy2(ROOT / name, self.root / name)
        guide = self.root / "INSTALL.md"
        guide.write_text(guide.read_text().replace("--ref main", "--ref staging"))
        with self.assertRaisesRegex(ValueError, "branch"):
            prepare(self.root)
