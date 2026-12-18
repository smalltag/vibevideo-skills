"""Validate production sources and build an isolated staging distribution."""

import argparse
import hashlib
import json
import re
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

from scripts.package import ROOT, read_json
from scripts.release import STAGING_RUNTIME, release, runtime_files

CDN = "https://store.cdn.bollo.video/public/vibevideo-skills/"
STAGING = "https://bollo-staging.jiangsu-10.zos.ctyun.cn/public/vibevideo-skills/"
STAGING_ID = "bollovideo-staging"
STAGING_VERSION = "0.1.0-preview.6"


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
    if staging:
        directory = root / "plugins" / plugin
        manifest = read_json(directory / ".codex-plugin/plugin.json")
        codex = read_json(directory / ".codex-mcp.json")["mcpServers"]
        local = codex.get(STAGING_ID + "-local", {})
        required_env = {"DBUS_SESSION_BUS_ADDRESS", "XDG_RUNTIME_DIR", "SYSTEMROOT", "TEMP", "TMP"}
        if (manifest["mcpServers"] != "./.codex-mcp.json" or codex.get(plugin) != servers[plugin]
                or set(codex) != {plugin, STAGING_ID + "-local"}
                or local.get("command") != "./bridge" or local.get("cwd") != "./"
                or local.get("args") or "connect_account" not in text
                or not required_env.issubset(local.get("env_vars", []))):
            raise ValueError("Invalid staging Codex pairing configuration")
    repo = "https://github.com/smalltag/vibevideo-skills"
    for ref in (f".git --ref {branch}", f".git#{branch}", f"/tree/{branch})"):
        if not any(line.endswith(repo + ref) for line in text.splitlines()):
            raise ValueError("Unexpected marketplace branch")
    forbidden = (CDN, "https://bollo.video", "https://mcp.bollo.video", "VIBEVIDEO_API_KEY") if staging else (
        STAGING, "staging.bollo.video", "VIBEVIDEO_STAGING_API_KEY", STAGING_ID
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
    return (text.replace("BolloVideo", "BolloVideo 测试版")
            .replace("VIBEVIDEO_API_KEY", "VIBEVIDEO_STAGING_API_KEY")
            .replace("https://mcp.bollo.video", "https://mcp.staging.bollo.video")
            .replace("https://bollo.video", "https://staging.bollo.video")
            .replace(CDN, STAGING))


def add_codex_pairing(root, source):
    """Overlay the preview only. Keep production and the Claude HTTP transport unchanged."""
    plugin = source / "plugins" / STAGING_ID
    skill = plugin / "skills" / STAGING_ID
    for name in (*STAGING_RUNTIME, "connection.md"):
        path = root / "staging" / name
        if path.resolve() != root.resolve() / "staging" / name:
            raise ValueError("Refusing linked staging input")
    for name in STAGING_RUNTIME:
        shutil.copyfile(root / "staging" / name, plugin / name)
    (plugin / "bridge").chmod(0o755)
    # Let the owner pair after installation instead of starting HTTP login immediately.
    market = source / ".agents/plugins/marketplace.json"
    obj = read_json(market)
    obj["plugins"][0]["policy"]["authentication"] = "ON_USE"
    market.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for name in (".codex-plugin/plugin.json", ".claude-plugin/plugin.json",
                 ".claude-plugin/marketplace.json"):
        path = (source if "marketplace" in name else plugin) / name
        obj = read_json(path)
        manifest = obj["plugins"][0] if "marketplace" in name else obj
        manifest["version"] = STAGING_VERSION
        if name.startswith(".codex-plugin"):
            manifest["mcpServers"] = "./.codex-mcp.json"
        path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    note = (root / "staging/connection.md").read_text(encoding="utf-8")
    ref = skill / "references/connection.md"
    ref.write_text(ref.read_text().replace("## 安装后的对话", note + "\n## 其他客户端的安装后对话"))
    entry = skill / "SKILL.md"
    entry.write_text(entry.read_text().replace("以及连接账号", "以及使用一次性连接码连接账号")
                     .replace("通过宿主", "遇到连接指令先阅读 [连接检查](references/connection.md)。"
                              "Codex 配对后仅使用 bollovideo-staging-local，不自动切换账号。\n\n通过宿主"))
    offline = source / "OFFLINE.md"
    offline.write_text(offline.read_text(encoding="utf-8")
                       .replace("以下示例使用 macOS 或 Linux。", "Codex 命令也适用于 Windows PowerShell。")
                       .replace("### Codex\n", "### Codex\n\nmacOS 和 Linux 请使用保留执行权限的解压方式。"
                                "安装前若启动器缺少执行权限，仅对已校验的包运行 "
                                "`chmod +x plugins/bollovideo-staging/bridge`。\n")
                       .replace("## 安装后的对话", note + "\n## 其他客户端的安装后对话"), encoding="utf-8")
    return note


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
            path.write_text(staging_text(data.decode()), encoding="utf-8")
        note = add_codex_pairing(root, source)
        bundle = release(source, STAGING_ID)
        guide = staging_text((root / "INSTALL.md").read_text(encoding="utf-8"))
        base_version = read_json(root / "plugins/bollovideo/.codex-plugin/plugin.json")["version"]
        guide = guide.replace(base_version, STAGING_VERSION).replace(
            "以下终端示例适用于 macOS 和 Linux。", "以下终端示例适用于 macOS 和 Linux，Codex 命令也适用于 Windows PowerShell。")
        guide = guide.replace("## 2. 安装后在对话中连接账号", "## 2. 安装后在对话中连接账号\n\n"
                              + note.replace("## Codex", "### Codex") + "\n### 其他连接方式")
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
