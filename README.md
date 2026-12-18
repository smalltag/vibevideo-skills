# BolloVideo Skills

将 BolloVideo 加到 Codex、Claude 或 WorkBuddy，使用图片生成、视频生成、音乐生成、剧本模式、无限画布和技能广场。

[安装、升级与连接账号](INSTALL.md) · [本地离线安装](OFFLINE.md)

`INSTALL.md` 发布为 CDN 上的 `skills.md`，是网站与 Agent 共用的在线安装说明，和插件内的 `SKILL.md` 分开维护。后者负责已安装后的工具调度。ZIP 内的 README.md 来自 OFFLINE.md，不依赖 GitHub。

## 维护与构建

### 分支命名

| 改动类型 | 分支格式 | 示例 |
| --- | --- | --- |
| 新增功能 | `feature/<简短描述>` | `feature/skills-account-linking` |
| 修复问题 | `fix/<简短描述>` | `fix/skills-staging-sync` |

前缀按改动类型选择，后面的简短描述说明具体改动。

### 插件目录与构建

- [.agents/plugins/marketplace.json](.agents/plugins/marketplace.json) 和 [.claude-plugin/marketplace.json](.claude-plugin/marketplace.json) 都指向 `plugins/bollovideo`。
- 在插件内维护各自的清单，共享 [技能](plugins/bollovideo/skills/bollovideo) 和远程 MCP 地址。Claude 使用 [HTTP 配置](plugins/bollovideo/.mcp.json)，Codex 的 [配置](plugins/bollovideo/.codex-mcp.json) 还包含本机连接工具。使用真实文件，避免安装到客户端缓存时丢失跨目录软链接。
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

同一份源码生成两套安装说明和离线包。网站通过后端运行时配置提供当前环境的安装说明和下载地址。Git 市场和离线包都内置对应环境的 MCP 地址。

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

- Staging 输出到 `dist/staging/<版本号>/`。从 `origin/staging` 创建同步分支并合入最新 `origin/main`，用同一主线提交生成的 `git/` 完整内容（含隐藏目录）更新分发文件。向 `staging` 提交 PR，合入时选择 **Create a merge commit**，保留主线历史。用 `storage/` 发布到测试桶。测试版的校验值由构建生成。重建同版本前移走旧输出目录，避免混入旧文件。
- Production 使用 `main` 上的源码和 `dist/releases/<版本号>/`。验收后确认主分支对应相同源码。不要把生成的 staging 分支合回 main。
- 构建只写本地文件。发布仍需手动操作。WorkBuddy 需单独核对连接器地址，客户端没有测试连接器时停止测试，避免复用生产授权。

### 发布到静态存储

1. 两个桶都使用 `public/vibevideo-skills/`。先把 ZIP 和 `SHA256SUMS` 上传到该路径的版本子目录。保留旧版本。仅改安装文案时可复用已校验的包。
2. 下载并验证摘要，依次将生成的 `skills.md` 和 `install.json` 上传到上述路径，建议缓存 60 秒。仅允许可信发布人修改。回滚时恢复历史说明与配置，已安装客户端单独确认回退。
3. 后端按部署环境设置 `SKILL_INSTALL_CONFIG_URL`（`install.json`）、`SKILL_INSTALL_GUIDE_URL`（`skills.md`）和 `SKILL_INSTALL_DOWNLOAD_URL`（版本 ZIP）。固定路径不变时，只更新下载地址。重启 API 后检查 `/api/config/app-config` 的 `data.skillInstall`，确认存储允许本站跨域读取。测试环境加载失败时禁止回退到生产。
4. 回读配置与说明，确认复制命令和下载按钮指向同一环境。在独立客户端分别测试 Git 和离线安装，核对 MCP 地址后用测试账号只读验证。

### Codex 桌面端一次性连接

两套发布物使用 `plugins/bollovideo/` 中的同一套连接实现，版本号取自插件清单。构建测试版时替换服务地址、凭据标识和环境文案。部署端沿用现有 `MCP_API_KEY_ENV`，测试为 `test`，生产为 `live`。无需额外的连接开关。

| 环境 | 本机服务 | 系统凭据标识 | 连接码前缀 |
| --- | --- | --- | --- |
| Staging | `bollovideo-staging-local` | `video.bollo.staging.codex` | `bvc_test_` |
| Production | `bollovideo-local` | `video.bollo.live.codex` | `bvc_live_` |

两套插件均从插件目录启动 `./bridge`。Windows 下 Codex 解析为 `bridge.cmd`。Git 和 ZIP 均需保留 Unix 启动器的可执行权限。请在更新的 Codex 客户端上验证启动和连接。安装后在授权页复制指令并在本人会话中发送。连接码在首次兑换前相当于临时凭证，不能转发。

| Codex 所在系统 | 本机依赖 | 凭据存储 |
| --- | --- | --- |
| Windows | 系统自带 Windows PowerShell 5.1 和 .NET Framework，允许在内存中编译插件的 C# 代码 | 当前用户的 Windows 凭据管理器 |
| macOS | 系统或 Codex 自带 Python 3.9+ | 登录钥匙串，沿用旧版条目 |
| Linux（含 WSL） | 系统或 Codex 自带 Python 3.9+、libsecret、桌面 D-Bus 会话 | Secret Service 已解锁的默认密钥库 |

各环境只向自己的 MCP 服务发送对应的 Bearer 凭证。系统凭据库不可用时不兑换连接码，不回退到明文文件。远程环境、无桌面 Linux 或受策略限制的设备可继续使用已有的手动授权。不同设备连接同一账号会轮换该账号在当前环境中的 Codex 密钥。

切换下载入口前，确认当前环境的 API 支持签发和兑换连接码，Git 市场与离线包版本一致。检查网关不会采集授权请求或响应正文。只使用专门的测试账号验收。连接工具本身调用一次 `list_assets`，不要重复查询。若工具列表未刷新，请重新加载插件。回退网页前可保留已配对的插件，停用它之前先在网站撤销或轮换对应密钥。
