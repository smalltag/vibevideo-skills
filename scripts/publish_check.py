"""Validate production sources and build an isolated staging distribution."""

import argparse
import hashlib
import json
import re
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

from scripts.package import ROOT, read_json
from scripts.release import release, runtime_files

CDN = "https://store.cdn.bollo.video/public/vibevideo-skills/"
STAGING = "https://bollo-staging.jiangsu-10.zos.ctyun.cn/public/vibevideo-skills/"
STAGING_ID = "bollovideo-staging"


def verify(root, bundle, staging=False):
    version = bundle.parent.name
    guide = (root / "INSTALL.md").read_bytes()
    config = (root / "install.json").read_bytes()
    text = guide.decode("utf-8").replace("\r\n", "\n")
    metadata = json.loads(config)
    cdn = STAGING if staging else CDN
    branch = "staging" if staging else "main"
    plugin = STAGING_ID if staging else "bollovideo"
    endpoint = "https://mcp.staging.bollo.video/mcp" if staging else "https://mcp.bollo.video/mcp"
    servers = read_json(root / "plugins" / plugin / ".mcp.json")["mcpServers"]
    if servers != {plugin: {"type": "http", "url": endpoint}} or endpoint not in text:
        raise ValueError("Unexpected MCP endpoint")
    directory = root / "plugins" / plugin
    manifest = read_json(directory / ".codex-plugin/plugin.json")
    codex = read_json(directory / ".codex-mcp.json")["mcpServers"]
    local = codex.get(plugin + "-local", {})
    required_env = {"DBUS_SESSION_BUS_ADDRESS", "XDG_RUNTIME_DIR", "SYSTEMROOT", "TEMP", "TMP"}
    if (manifest["mcpServers"] != "./.codex-mcp.json" or codex.get(plugin) != servers[plugin]
            or set(codex) != {plugin, plugin + "-local"}
            or local.get("command") != "./bridge" or local.get("cwd") != "./"
            or local.get("args") or "connect_account" not in text
            or not required_env.issubset(local.get("env_vars", []))):
        raise ValueError("Invalid Codex pairing configuration")
    key_env = "test" if staging else "live"
    store = "staging" if staging else "live"
    site = "staging.bollo.video" if staging else "bollo.video"
    for name in ("bridge.py", "bridge.cs"):
        bridge = (directory / name).read_text(encoding="utf-8")
        for value in (plugin + "-local", f"video.bollo.{store}.codex", f"bvc_{key_env}_",
                      f"vvk_{key_env}_", site, f"mcp.{site}"):
            if value not in bridge:
                raise ValueError(f"Unexpected pairing configuration in {name}")
    if f"bvc_{key_env}_" not in text or f"{plugin}-local.connect_account" not in text:
        raise ValueError("Guide does not match the Codex plugin")
    repo = "https://github.com/smalltag/vibevideo-skills"
    for ref in (f".git --ref {branch}", f".git#{branch}", f"/tree/{branch})"):
        if not any(line.endswith(repo + ref) for line in text.splitlines()):
            raise ValueError("Unexpected marketplace branch")
    forbidden = (CDN, "https://bollo.video", "https://mcp.bollo.video", "VIBEVIDEO_API_KEY", "bvc_live_", "vvk_live_",
                 "video.bollo.live.codex") if staging else (
        STAGING, "staging.bollo.video", "VIBEVIDEO_STAGING_API_KEY", STAGING_ID,
        "bvc_test_", "vvk_test_", "video.bollo.staging.codex"
    )
    for data in [guide, config, *runtime_files(root, plugin).values()]:
        if any(value.encode() in data for value in forbidden):
            raise ValueError("Cross-environment reference")
    links = re.findall(r"^\[offline-kit\]:[ \t]+(\S+)$", text, re.M)
    if links != [f"{cdn}{version}/{bundle.name}"]:
        raise ValueError("Update the offline-kit URL in INSTALL.md")
    digest = hashlib.sha256(bundle.read_bytes()).hexdigest()
    if f"`{digest}`" not in text or f"最新版本为 `{version}`" not in text:
        raise ValueError("Update the version and SHA-256 in INSTALL.md")
    if metadata["guideUrl"] != cdn + "skills.md":
        raise ValueError("Unexpected public guide URL")
    for locale in ("zh", "en", "ja"):
        template = metadata["instructions"][locale]
        if template.count("{guideUrl}") != 1 or "://" in template or "{downloadUrl}" in template:
            raise ValueError(f"Unexpected link in {locale} instruction")
    (bundle.parent / "skills.md").write_bytes(guide)
    (bundle.parent / "install.json").write_bytes(config)
    return bundle.parent


def staging_text(text):
    # Keep the GitHub repository, object keys and archive names unchanged.
    text = re.sub(r"\bbollovideo\b(?!-)", STAGING_ID, text)
    text = text.replace("bollovideo-local", STAGING_ID + "-local")
    return (text.replace("BolloVideo", "BolloVideo 测试版")
            .replace("VIBEVIDEO_API_KEY", "VIBEVIDEO_STAGING_API_KEY")
            .replace("https://mcp.bollo.video", "https://mcp.staging.bollo.video")
            .replace("https://bollo.video", "https://staging.bollo.video")
            .replace("bvc_live_", "bvc_test_")
            .replace("Codex 生产密钥", "Codex 测试密钥")
            .replace("先检查插件是否已更新", "先检查测试版插件是否已更新")
            .replace(CDN, STAGING))


def staging_bridge(text):
    """Bind the same desktop client to the staging service and credential store."""
    return (text.replace("bollovideo-local", "bollovideo-staging-local")
            .replace("bollo.video", "staging.bollo.video")
            .replace("video.bollo.live.codex", "video.bollo.staging.codex")
            .replace("bvc_live", "bvc_test")
            .replace("vvk_live_", "vvk_test_")
            .replace("invalid_live_credential", "invalid_staging_credential")
            .replace("production", "staging"))


def prepare(root=ROOT, env="production"):
    if env not in ("production", "staging"):
        raise ValueError("Unknown environment")
    if env == "production":
        return verify(root, release(root))

    # Render only the same allowlisted files that go into the offline kit.
    with TemporaryDirectory() as tmp:
        source = Path(tmp)
        for name, data in runtime_files(root, "bollovideo").items():
            path = source / staging_text(name)
            path.parent.mkdir(parents=True, exist_ok=True)
            render = staging_bridge if path.name.startswith("bridge") else staging_text
            path.write_bytes(render(data.decode().replace("\r\n", "\n")).encode())
            if path.name == "bridge":
                path.chmod(0o755)
        bundle = release(source, STAGING_ID)
        guide = staging_text((root / "INSTALL.md").read_text(encoding="utf-8"))
        guide = guide.replace("--ref main", "--ref staging").replace(".git#main", ".git#staging")
        guide = guide.replace("/tree/main", "/tree/staging")
        digest = hashlib.sha256(bundle.read_bytes()).hexdigest()
        guide = re.sub(r"(?<=SHA-256 为 `)[0-9a-f]{64}", digest, guide)
        (source / "INSTALL.md").write_text(guide, encoding="utf-8")
        config = read_json(root / "install.json")
        config["guideUrl"] = STAGING + "skills.md"
        for lang, label in {"zh": "【测试环境】", "en": "[Staging] ", "ja": "【テスト環境】"}.items():
            config["instructions"][lang] = label + config["instructions"][lang]
        (source / "install.json").write_text(json.dumps(config, ensure_ascii=False, indent=2) + "\n")
        folder = verify(source, bundle, staging=True)
        output = root / "dist/staging" / folder.name
        # Never merge an old build (or stray files) into a new distribution.
        if output.exists():
            raise FileExistsError(f"Move the previous build aside first: {output}")
        shutil.copytree(folder, output / "storage")
        shutil.copytree(source, output / "git", ignore=shutil.ignore_patterns("dist"))
        return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--env", choices=("production", "staging"), required=True)
    print(prepare(env=parser.parse_args().env))
