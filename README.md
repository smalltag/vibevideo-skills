# VibeVideo Skills

将 VibeVideo 加到 Codex、Claude 或 WorkBuddy，生成图片、视频和音乐，或在画布中编排镜头。

## 给安装助手

收到安装请求时，按当前会话所属的客户端执行下面对应的一节。**只安装当前客户端。** 同一台电脑可能装有多款客户端，不要依据某个目录或命令是否存在来猜测。无法判断时再询问用户。

先检查是否已有同源插件或技能。已安装时直接检查连接。若同名条目来自其他源，先说明冲突，不覆盖用户配置。以下命令使用预览分支，适用于 macOS 或 Linux 上的终端。遇到网络或权限错误时，告诉用户失败在哪一步，勿把安装成功当作账号已连接。

| 当前客户端 | 安装内容 |
| --- | --- |
| [Codex](#codex) | 插件、技能和 MCP 配置 |
| [Claude](#claude) | Claude Code 插件或桌面版插件包 |
| [WorkBuddy](#workbuddy) | 本地技能，复用 BolloVideo 连接器 |

## GitHub 暂时不可用时

从安装页面下载完整离线包，保留隐藏文件并按解压目录中的 README.md 操作。包内包含两个本地插件市场、Claude 插件 ZIP 和 WorkBuddy 技能 ZIP，安装无需访问 GitHub。已拿到离线包时跳过以下在线安装命令。

## Codex

使用 Codex CLI 安装。已登记该来源时跳过第一条命令。

```sh
codex plugin marketplace add https://github.com/smalltag/vibevideo-skills.git --ref feature/skill-plugin-distribution
codex plugin add vibevideo@vibevideo
```

### 安装后，在 Codex 对话里连接账号

1. 安装成功后，执行 `codex mcp list` 或检查当前客户端的 MCP 设置，只汇报 `vibevideo` 的状态。已有可用授权则直接进行下方的只读验证。
2. 需要授权时，在本次对话中告诉用户「VibeVideo 已安装。请在 Codex 的 MCP 设置中连接 vibevideo，完成授权后告诉我。」如果当前环境支持交互式 OAuth，也可以使用 `codex mcp login vibevideo` 发起授权，由用户本人在浏览器确认。不要向聊天粘贴密钥或回调链接。
3. 授权完成后继续验证。如果当前会话还没加载新工具，请用户新建会话并发送「用 $vibevideo 检查我的账号连接」。仅在需要刷新时提示这一步。
4. 若出现 `Dynamic client registration not supported`，说明当前服务与客户端的自动注册流程不兼容。说明「插件已安装，账号尚未连接」，不要循环登录。已持有该环境个人 Key 的用户可按[连接检查](plugins/vibevideo/skills/vibevideo/references/connection.md)操作。

## Claude

使用 Claude Code 时执行以下命令。已登记该来源时跳过第一条命令。

```sh
claude plugin marketplace add https://github.com/smalltag/vibevideo-skills.git#feature/skill-plugin-distribution
claude plugin install vibevideo@vibevideo
```

使用 Claude 桌面版时，可在支持自定义插件的 Customize → Plugins 中上传构建产物 `dist/vibevideo-claude-plugin-*.zip`。若需要构建，请下载[本分支源码](https://github.com/smalltag/vibevideo-skills/archive/refs/heads/feature/skill-plugin-distribution.zip)，解压后在仓库根目录运行 `python3 scripts/package.py`。无法访问本地文件时不要宣称已安装。

由用户在 Claude 中完成 VibeVideo 连接授权，加载新插件后执行只读验证。

## WorkBuddy

1. 检查已有的 BolloVideo 连接器及附带技能。已有相同能力时无需重复安装。
2. 需要独立技能时，下载[本分支源码](https://github.com/smalltag/vibevideo-skills/archive/refs/heads/feature/skill-plugin-distribution.zip)，只将 `plugins/vibevideo/skills/vibevideo/` 中的 `SKILL.md` 和完整的 `references/` 复制到当前用户的 WorkBuddy 技能目录下的 `vibevideo/`。macOS 上的目标文件为 `~/.workbuddy/skills/vibevideo/SKILL.md`。也可直接解压 `dist/vibevideo-workbuddy-skill-*.zip` 到技能目录。
3. 重新加载技能。在「专家·技能·连接器」中检查 BolloVideo 连接器，由用户完成授权后执行只读验证。技能包不会自动注册连接器。

## 只读验证

在当前客户端中调用 VibeVideo 的 `list_assets`，参数为 `{"page":1,"page_size":1}`。此操作会读取最多一条素材记录。遵守客户端权限提示，只汇报连接状态，不展示素材、链接或个人信息，不提交生成任务。

- 返回有效列表（包括空列表）时，回复「VibeVideo 已连接，已验证素材读取权限」。这次检查不验证生成或画布权限。
- 工具不可见、用户未允许读取或只有公开的模型列表可用时，回复「已安装，账号权限尚未验证」。不要用模型列表或工具清单判定登录成功。
- 返回 401 时引导重新授权，403 时提示缺少素材读取权限。其他错误按实际失败原因说明，避免重复提交。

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

### 备用下载源

运行 `python3 -m scripts.release`，得到 `dist/releases/<version>/`。只分发该版本目录中的 README.md、完整 ZIP 与 SHA256SUMS。ZIP 包含[本地安装说明](OFFLINE.md)，无需 GitHub、npm 或 Python 即可安装。

发布前从干净的提交构建，检查文件列表和摘要。先上传 ZIP 和校验文件，再上传 README，最后更新官网链接。官网保留该版本的 SHA-256，避免仅信任下载源内的摘要。不要覆盖已发布的版本路径。回滚时切回上一版链接与摘要。
