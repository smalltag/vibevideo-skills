# BolloVideo Skills

将 BolloVideo 加到 Codex、Claude 或 WorkBuddy，使用图片生成、视频生成、音乐生成、剧本模式、无限画布和技能广场。

[安装、升级与连接账号](INSTALL.md) · [本地离线安装](OFFLINE.md)

`INSTALL.md` 发布为 CDN 上的 `skills.md`，是网站与 Agent 共用的在线安装说明，和插件内的 `SKILL.md` 分开维护。后者负责已安装后的工具调度。ZIP 内的 README.md 来自 OFFLINE.md，不依赖 GitHub。

## 维护与构建

- [.agents/plugins/marketplace.json](.agents/plugins/marketplace.json) 和 [.claude-plugin/marketplace.json](.claude-plugin/marketplace.json) 都指向 `plugins/vibevideo`。
- 在插件内维护各自的清单，共享 [MCP 配置](plugins/vibevideo/.mcp.json) 和 [skills/vibevideo](plugins/vibevideo/skills/vibevideo)。使用真实文件，避免安装到客户端缓存时丢失跨目录软链接。
- 改版本时同步两份插件清单和 Claude 市场条目。构建仅使用 Python 3.10+ 标准库，生成的 ZIP 不提交到仓库。

```sh
python3 scripts/package.py
python3 -m unittest discover -s tests
```

安装了 Claude Code 时还可以运行清单检查。

```sh
claude plugin validate . --strict
claude plugin validate ./plugins/vibevideo --strict
```

### 发布到静态存储

1. 修改插件内容和版本后运行 `python3 -m scripts.release`。将生成的版本号、SHA-256、对应版本 ZIP 的 CDN 地址更新到根目录 INSTALL.md，保留 Markdown 中的 `[offline-kit]:` 引用。复制文案或说明地址变更才需要调整 install.json。
2. 提交并推送 GitHub。从干净的目标提交运行 `python3 -m scripts.publish_check`。校验通过后从 dist/releases/ 对应版本目录取产物。预览使用 feature/skill-plugin-distribution，正式发布前将文档中的市场来源切到正式引用。
3. 先将 ZIP 和 SHA256SUMS 上传到 public/vibevideo-skills/ 下的新版本目录。不要覆盖旧版。下载校验成功后，将校验产生的 skills.md 和 install.json 原样同步到 public/vibevideo-skills/ 根目录，先更新说明，最后更新配置。两份文件建议缓存 60 秒，使用 UTF-8 文本和 JSON。只允许可信发布人修改。
4. 回读 CDN 比对两个文件和 GitHub 提交。官网的下载按钮与客户端使用同一个 offline-kit 引用。回滚时重新发布历史提交的说明与配置。已安装的插件仍需在客户端确认升级或回退。

当前为手动发布，没有配置自动写入生产存储的 GitHub Actions。只修改安装说明或文案，无需改动已发布的 ZIP。
