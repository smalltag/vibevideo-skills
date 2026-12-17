"""Build an offline kit and verify its online guide before manual publication."""

import hashlib
import json
import re

from scripts.package import ROOT
from scripts.release import release

CDN = "https://store.cdn.bollo.video/public/vibevideo-skills/"


def prepare(root=ROOT):
    bundle = release(root)
    version = bundle.parent.name
    guide = (root / "INSTALL.md").read_bytes()
    config = (root / "install.json").read_bytes()
    text = guide.decode("utf-8")
    metadata = json.loads(config)
    links = re.findall(r"^\[offline-kit\]:[ \t]+(\S+)$", text, re.M)
    if links != [f"{CDN}{version}/{bundle.name}"]:
        raise ValueError("Update the offline-kit URL in INSTALL.md")
    digest = hashlib.sha256(bundle.read_bytes()).hexdigest()
    if f"`{digest}`" not in text or f"最新版本为 `{version}`" not in text:
        raise ValueError("Update the version and SHA-256 in INSTALL.md")
    if metadata["guideUrl"] != CDN + "skills.md":
        raise ValueError("Unexpected public guide URL")
    for locale in ("zh", "en", "ja"):
        template = metadata["instructions"][locale]
        if template.count("{guideUrl}") != 1 or "://" in template or "{downloadUrl}" in template:
            raise ValueError(f"Unexpected link in {locale} instruction")
    (bundle.parent / "skills.md").write_bytes(guide)
    (bundle.parent / "install.json").write_bytes(config)
    return bundle.parent


if __name__ == "__main__":
    print(prepare())
