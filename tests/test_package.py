import json
import re
import unittest
from pathlib import Path
from shutil import copytree
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from scripts.package import ROOT, build, read_json


class PackageTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        for folder in (".agents", ".claude-plugin", "plugins"):
            copytree(ROOT / folder, self.root / folder, symlinks=True)
        self.plugin = self.root / "plugins/bollovideo"

    def test_marketplaces_use_one_plugin(self):
        codex = read_json(self.root / ".agents/plugins/marketplace.json")["plugins"][0]
        claude = read_json(self.root / ".claude-plugin/marketplace.json")["plugins"][0]
        for source in (codex["source"]["path"], claude["source"]):
            self.assertEqual(self.root / source, self.plugin)
        manifest = read_json(self.plugin / ".codex-plugin/plugin.json")
        self.assertEqual(self.plugin / manifest["mcpServers"], self.plugin / ".codex-mcp.json")
        self.assertEqual(codex["policy"]["authentication"], "ON_USE")
        self.assertEqual(self.plugin / manifest["skills"], self.plugin / "skills")

    def test_install_page_capabilities(self):
        codex = read_json(self.plugin / ".codex-plugin/plugin.json")
        claude = read_json(self.plugin / ".claude-plugin/plugin.json")
        self.assertEqual(codex["interface"]["displayName"], "BolloVideo")
        self.assertEqual(codex["description"], claude["description"])
        skill = (self.plugin / "skills/bollovideo/SKILL.md").read_text()
        for label in ("图片生成", "视频生成", "音乐生成", "剧本模式", "无限画布", "技能广场"):
            self.assertIn(label, codex["description"])
            self.assertIn(f"[{label}](references/", skill)

    def test_archives_share_instructions_and_resolve_references(self):
        wb, cc = build(self.root)
        with ZipFile(wb) as workbuddy, ZipFile(cc) as claude:
            entry = "bollovideo/SKILL.md"
            links = re.findall(r"\]\((references/[^)]+)\)", workbuddy.read(entry).decode())
            self.assertTrue(links)
            expected = {entry, *(f"bollovideo/{link}" for link in links)}
            self.assertEqual(set(workbuddy.namelist()), expected)
            self.assertEqual(set(claude.namelist()), {
                ".mcp.json", ".claude-plugin/plugin.json", *(f"skills/{n}" for n in expected)
            })
            for name in expected:
                source = (self.plugin / "skills" / name).read_bytes()
                self.assertEqual(workbuddy.read(name), source)
                self.assertEqual(claude.read(f"skills/{name}"), source)
            server = json.loads(claude.read(".mcp.json"))["mcpServers"]["bollovideo"]
            self.assertEqual(server, {"type": "http", "url": "https://mcp.bollo.video/mcp"})

    def test_rejects_version_drift(self):
        path = self.plugin / ".claude-plugin/plugin.json"
        path.write_text('{"version":"out-of-sync"}', encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "versions"):
            build(self.root)

    def test_rejects_linked_files(self):
        (self.plugin / "skills/linked").symlink_to(self.root / "shared")
        with self.assertRaisesRegex(ValueError, "symlinks"):
            build(self.root)
