"""Build Claude and WorkBuddy archives from the shared BolloVideo Skill."""

import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_zip(path, files):
    with ZipFile(path, "w") as archive:
        for name, data in sorted(files.items()):
            # Keep timestamps stable across checkouts.
            info = ZipInfo(name)
            if name.endswith(("/plugins/bollovideo/bridge", "/plugins/bollovideo-staging/bridge")):
                info.create_system = 3
                info.external_attr = 0o100755 << 16
            archive.writestr(info, data, compress_type=ZIP_DEFLATED)


def build(root=ROOT, plugin_id="bollovideo"):
    plugin = root / "plugins" / plugin_id
    if plugin.is_symlink() or any(p.is_symlink() for p in plugin.rglob("*")):
        raise ValueError("Plugin files must not be symlinks")

    versions = {
        read_json(plugin / ".codex-plugin/plugin.json")["version"],
        read_json(plugin / ".claude-plugin/plugin.json")["version"],
        read_json(root / ".claude-plugin/marketplace.json")["plugins"][0]["version"],
    }
    if len(versions) != 1:
        raise ValueError("Align the plugin and marketplace versions")
    version = versions.pop()

    # Only ship portable instructions and references, never local client settings.
    skill = plugin / "skills" / plugin_id
    sources = [skill / "SKILL.md", *(skill / "references").rglob("*.md")]
    shared = {p.relative_to(skill.parent).as_posix(): p.read_bytes() for p in sources}
    claude = {f"skills/{name}": data for name, data in shared.items()}
    for name in (".claude-plugin/plugin.json", ".mcp.json"):
        claude[name] = (plugin / name).read_bytes()

    dist = root / "dist"
    dist.mkdir(exist_ok=True)
    workbuddy_zip = dist / f"{plugin_id}-workbuddy-skill-{version}.zip"
    claude_zip = dist / f"{plugin_id}-claude-plugin-{version}.zip"
    write_zip(workbuddy_zip, shared)
    write_zip(claude_zip, claude)
    return workbuddy_zip, claude_zip


if __name__ == "__main__":
    for output in build():
        print(output)
