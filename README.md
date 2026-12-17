# BolloVideo Skills

将 BolloVideo 加到 Codex、Claude 或 WorkBuddy，使用图片生成、视频生成、音乐生成、剧本模式、无限画布和技能广场。

[安装、升级与连接账号](INSTALL.md) · [本地离线安装](OFFLINE.md)

`INSTALL.md` 发布为 CDN 上的 `skills.md`，是网站与 Agent 共用的在线安装说明，和插件内的 `SKILL.md` 分开维护。后者负责已安装后的工具调度。ZIP 内的 README.md 来自 OFFLINE.md，不依赖 GitHub。

## 维护与构建

- [.agents/plugins/marketplace.json](.agents/plugins/marketplace.json) 和 [.claude-plugin/marketplace.json](.claude-plugin/marketplace.json) 都指向 `plugins/bollovideo`。
- 在插件内维护各自的清单，共享 [MCP 配置](plugins/bollovideo/.mcp.json) 和 [skills/bollovideo](plugins/bollovideo/skills/bollovideo)。使用真实文件，避免安装到客户端缓存时丢失跨目录软链接。
- 改版本时同步两份插件清单和 Claude 市场条目。构建仅使用 Python 3.10+ 标准库，生成的 ZIP 不提交到仓库。

```sh
python3 scripts/package.py
python3 -m unittest discover -s tests
```

安装了 Claude Code 时还可以运行清单检查。

```sh
claude plugin validate . --strict
claude plugin validate ./plugins/bollovideo --strict
```

### Staging / Production

同一份源码生成两套安装说明和离线包。安装页选择环境，用户的助手按说明选择客户端。Git 市场和离线包都内置对应环境的 MCP 地址。

| 配置 | Staging | Production |
| --- | --- | --- |
| 站点 | `staging.bollo.video` | `bollo.video` |
| Git 市场分支 | `staging` | `main` |
| 市场、插件、MCP 名称 | `bollovideo-staging` | `bollovideo` |
| MCP | `https://mcp.staging.bollo.video/mcp` | `https://mcp.bollo.video/mcp` |
| 个人密钥变量 | `VIBEVIDEO_STAGING_API_KEY` | `VIBEVIDEO_API_KEY` |
| 存储桶 | `bollo-staging` | `bolloart-prod` |
| 安装配置 | [测试配置](https://bollo-staging.jiangsu-10.zos.ctyun.cn/public/vibevideo-skills/install.json) | [生产配置](https://store.cdn.bollo.video/public/vibevideo-skills/install.json) |

### 构建与验收

插件内容变更时同步升级版本，运行 `python3 -m scripts.release`，将生产 ZIP 的版本、SHA-256 和下载地址更新到 `INSTALL.md`，保留 `[offline-kit]:` 引用。提交后从干净的同一提交分别运行以下命令。

```sh
python3 -m scripts.publish_check --env staging
python3 -m scripts.publish_check --env production
```

- Staging 输出到 `dist/staging/<版本号>/`。将 `git/` 的内容（含隐藏目录）作为独立分发提交发布到 `staging` 分支。用 `storage/` 发布到测试桶。测试版的校验值由构建生成。重建同版本前移走旧输出目录，避免混入旧文件。
- Production 使用 `main` 上的源码和 `dist/releases/<版本号>/`。验收后确认主分支对应相同源码。不要把生成的 staging 分支合回 main。
- 构建只写本地文件。发布仍需手动操作。WorkBuddy 需单独核对连接器地址，客户端没有测试连接器时停止测试，避免复用生产授权。

### 发布到静态存储

1. 两个桶都使用 `public/vibevideo-skills/`。先把 ZIP 和 `SHA256SUMS` 上传到该路径的版本子目录。保留旧版本。仅改安装文案时可复用已校验的包。
2. 下载并验证摘要，依次将生成的 `skills.md` 和 `install.json` 上传到上述路径，建议缓存 60 秒。仅允许可信发布人修改。回滚时恢复历史说明与配置，已安装客户端单独确认回退。
3. 网站分别设置 `NEXT_PUBLIC_SKILLS_CONFIG_URL`、`NEXT_PUBLIC_SKILLS_GUIDE_URL`、`NEXT_PUBLIC_SKILLS_DOWNLOAD_URL`，对应本环境的配置、指南和版本 ZIP。检查前端允许该存储域名，存储允许站点跨域读取，站内备用 `/skills.md` 也指向同一环境。测试环境加载失败时禁止回退到生产。
4. 回读配置与说明，确认复制命令和下载按钮指向同一环境。在独立客户端分别测试 Git 和离线安装，核对 MCP 地址后用测试账号只读验证。
