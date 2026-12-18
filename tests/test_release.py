import hashlib
import tempfile
import unittest
from pathlib import Path
from shutil import copy2, copytree
from zipfile import ZipFile

from scripts.package import ROOT, read_json
from scripts.release import release
from scripts.publish_check import prepare


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        for folder in (".agents", ".claude-plugin", "plugins", "staging"):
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
            self.assertFalse(any(n.endswith(("bridge.py", ".codex-mcp.json")) for n in names))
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
        self.assertEqual((plugin / "bridge.py").read_bytes(), (ROOT / "staging/bridge.py").read_bytes())
        self.assertIn("connect_account", guide)
        self.assertIn("connection_code", (plugin / "skills/bollovideo-staging/references/connection.md").read_text())
        self.assertEqual(read_json(plugin / ".codex-plugin/plugin.json")["mcpServers"], "./.codex-mcp.json")
        self.assertEqual(read_json(git / ".agents/plugins/marketplace.json")["plugins"][0]["policy"]["authentication"], "ON_USE")
        bundle = next(storage.glob("*.zip"))
        self.assertIn(hashlib.sha256(bundle.read_bytes()).hexdigest(), guide)
        with ZipFile(bundle) as archive:
            for path in (git / "plugins").rglob("*"):
                if path.is_file():
                    key = f"{bundle.stem}/{path.relative_to(git).as_posix()}"
                    self.assertEqual(archive.read(key), path.read_bytes())
        self.assertIn("https://mcp.staging.bollo.video/mcp",
                      (git / "plugins/bollovideo-staging/.mcp.json").read_text())
        self.assertNotIn("staging", (self.root / "plugins/bollovideo/.mcp.json").read_text())

    def test_production_rejects_staging_branch(self):
        for name in ("INSTALL.md", "install.json"):
            copy2(ROOT / name, self.root / name)
        guide = self.root / "INSTALL.md"
        guide.write_text(guide.read_text().replace("--ref main", "--ref staging"))
        with self.assertRaisesRegex(ValueError, "branch"):
            prepare(self.root)
