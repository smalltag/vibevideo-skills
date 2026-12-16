# VibeVideo Skills

在 Codex、Claude 或 WorkBuddy 中使用 VibeVideo 生成图片、视频和音乐，或在画布里编排多个镜头。

本分支是安装预览。Codex 和 Claude Code 共用[同一个插件目录](plugins/vibevideo)，WorkBuddy 使用同一份 [Skill](plugins/vibevideo/skills/vibevideo/SKILL.md)。生成和画布工具由远程 MCP 服务提供。安装后需要连接自己的账号，生成任务可能消耗积分。

## 本地安装

下载并解压当前分支，或切换到该分支。在仓库根目录按所用客户端选择一种安装方式。下面的命令适用于 macOS 和 Linux。

### Codex CLI

```sh
codex plugin marketplace add "$PWD"
codex plugin add vibevideo@vibevideo
```

### Claude Code

```sh
claude plugin marketplace add "$PWD"
claude plugin install vibevideo@vibevideo
```

两种命令都会登记本地目录，请保留目录以便后续更新。安装完成后新建会话，在客户端的 MCP 设置中检查 `vibevideo` 并按提示授权。已手动配置过同一服务的用户请检查是否重复启用。

### Claude 插件 ZIP

按下方步骤构建。在支持上传自定义插件的客户端，打开 Customize → Plugins，选择 `dist/vibevideo-claude-plugin-*.zip`。如果组织限制安装，先检查管理员策略。

### WorkBuddy 手动安装

1. 已连接 BolloVideo 且自带技能覆盖所需任务时，直接使用即可。
2. 需要单独安装时，解压 `dist/vibevideo-workbuddy-skill-*.zip`，将其中的 `vibevideo/` 放到本地技能目录。macOS 上检查 `~/.workbuddy/skills/vibevideo/SKILL.md`，不要覆盖已有的自定义技能。
3. 重新加载技能，在连接器中确认 BolloVideo 已授权。这个 ZIP 只包含技能说明与参考资料，不会注册 MCP 服务或复制账号凭据。

## 验证安装

在新会话中试一句“用 VibeVideo 查询可用的生图模型，只展示可选规格，不要提交生成任务。”

确认客户端实际调用了 `list_generation_capabilities` 并返回模型或规格。若只能读取说明、找不到工具或授权失败，请按[连接检查](plugins/vibevideo/skills/vibevideo/references/connection.md)排查。请勿把密钥发到聊天中。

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
