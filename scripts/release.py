"""Prepare a self-contained, versioned directory for static file hosting."""

import hashlib
import re

from scripts.package import ROOT, build, read_json, write_zip


STAGING_RUNTIME = (".codex-mcp.json", "bridge", "bridge.py", "bridge.cmd", "bridge.cs")


def runtime_files(root, plugin_id):
    plugin = root / "plugins" / plugin_id
    # Only publish runtime inputs, never a working tree, local config or build scripts.
    paths = [
        ".agents/plugins/marketplace.json",
        ".claude-plugin/marketplace.json",
        f"plugins/{plugin_id}/.codex-plugin/plugin.json",
        f"plugins/{plugin_id}/.claude-plugin/plugin.json",
        f"plugins/{plugin_id}/.mcp.json",
        f"plugins/{plugin_id}/skills/{plugin_id}/SKILL.md",
        f"plugins/{plugin_id}/skills/{plugin_id}/agents/openai.yaml",
    ]
    if plugin_id == "bollovideo-staging":
        paths.extend(f"plugins/{plugin_id}/{name}" for name in STAGING_RUNTIME)
    refs = plugin / "skills" / plugin_id / "references"
    paths.extend(p.relative_to(root).as_posix() for p in refs.glob("*.md"))
    for name in [*paths, "OFFLINE.md"]:
        if (root / name).resolve() != root.resolve() / name:
            raise ValueError(f"Refusing linked release file: {name}")
    return {name: (root / name).read_bytes() for name in [*paths, "OFFLINE.md"]}


def release(root=ROOT, plugin_id="bollovideo"):
    plugin = root / "plugins" / plugin_id
    version = read_json(plugin / ".codex-plugin/plugin.json")["version"]
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+(?:-[a-zA-Z0-9.-]+)?", version):
        raise ValueError("Invalid release version")
    packages = build(root, plugin_id)
    release_dir = root / "dist/releases" / version
    release_dir.mkdir(parents=True, exist_ok=True)

    files = runtime_files(root, plugin_id)
    files["README.md"] = files.pop("OFFLINE.md")
    for package in packages:
        files[f"packages/{package.name}"] = package.read_bytes()

    bundle = release_dir / f"vibevideo-{version}.zip"
    write_zip(bundle, {f"vibevideo-{version}/{k}": v for k, v in files.items()})
    digest = hashlib.sha256(bundle.read_bytes()).hexdigest()
    (release_dir / "SHA256SUMS").write_text(f"{digest}  {bundle.name}\n", encoding="utf-8")
    readme = (
        f"# BolloVideo {version}\n\n"
        f"下载同目录的 [{bundle.name}]({bundle.name})，验证 SHA-256 后解压。"
        f"如果摘要不匹配，停止安装。\n\n`{digest}`\n\n"
        "进入解压后的目录，以下路径均相对于该目录。\n\n"
    )
    (release_dir / "README.md").write_text(
        readme + files["README.md"].decode("utf-8"), encoding="utf-8"
    )
    return bundle


if __name__ == "__main__":
    print(release())
