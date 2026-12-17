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

当前采用手动发布。以下步骤使用 production 的存储路径。发布前先核对下方的环境配置。

1. 修改插件后同步更新版本，运行 `python3 -m scripts.release`。把版本号、SHA-256 和 ZIP 的 CDN 地址写入 `INSTALL.md`，保留 `[offline-kit]:` 引用。仅修改安装说明或复制文案时，可以沿用已发布的 ZIP。
2. 提交并推送到 GitHub。在工作区干净的目标提交上运行 `python3 -m scripts.publish_check`，从 `dist/releases/<版本号>/` 取出校验通过的产物。
3. 将新版本的 ZIP 和 `SHA256SUMS` 上传到 `public/vibevideo-skills/<版本号>/`，保留历史版本。下载并校验 ZIP 后，依次将 `skills.md` 和 `install.json` 上传到 `public/vibevideo-skills/`。两份文件建议缓存 60 秒，仅允许可信发布人修改。
4. 从 CDN 回读安装说明和配置，与本次构建产物比对。确认官网和客户端通过同一个 `[offline-kit]` 引用下载离线包。回滚时恢复历史版本的说明和配置，已安装的插件仍需在客户端确认回退。

### Staging / Production

下表是计划采用的分发配置。安装页按环境读取对应目录的 `install.json`，再通过 `guideUrl` 获取安装说明。

| 环境 | 安装页所在站点 | 插件市场分支 | MCP 地址 | CDN 目录 |
| --- | --- | --- | --- | --- |
| Staging | `staging.bollo.video` | `staging` | `https://mcp.staging.bollo.video/mcp` | `public/vibevideo-skills/staging/` |
| Production | `bollo.video` | `main` | `https://mcp.bollo.video/mcp` | `public/vibevideo-skills/` |

**当前限制**：插件和离线包固定连接 production，发布脚本也只校验 production 的 CDN 路径。仅从 staging 网站安装仍会连接生产服务，请勿使用测试凭证。

- **Staging 验收**前，先接入独立的市场分支、安装说明和离线包，核对 Git 安装和离线安装的 MCP 地址均指向 staging。
- **Production 发布**前，确认验收通过的代码已合入 `main`，并将 `INSTALL.md` 中 Codex、Claude 的市场来源和源码链接从当前 PR 分支切换到 `main`。发布校验尚未检查 Git 分支。
