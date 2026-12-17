import hashlib
import tempfile
import unittest
from pathlib import Path
from shutil import copy2, copytree
from zipfile import ZipFile

from scripts.package import ROOT
from scripts.release import release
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
        (self.root / "plugins/vibevideo/.env").write_text("local")
        bundle = release(self.root)
        digest = hashlib.sha256(bundle.read_bytes()).hexdigest()
        self.assertEqual(digest, hashlib.sha256(release(self.root).read_bytes()).hexdigest())
        self.assertIn(digest, (bundle.parent / "README.md").read_text())
        self.assertEqual((bundle.parent / "SHA256SUMS").read_text(), f"{digest}  {bundle.name}\n")
        with ZipFile(bundle) as archive:
            self.assertIsNone(archive.testzip())
            names = [n.split("/", 1)[1] for n in archive.namelist()]
            self.assertIn("README.md", names)
            self.assertIn(".agents/plugins/marketplace.json", names)
            self.assertIn(".claude-plugin/marketplace.json", names)
            self.assertIn("plugins/vibevideo/.mcp.json", names)
            self.assertIn("plugins/vibevideo/skills/vibevideo/references/connection.md", names)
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
