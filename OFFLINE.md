# BolloVideo 测试版 本地安装

这份安装包支持 Codex、Claude 和 WorkBuddy。安装文件已全部包含在内，使用生成及素材工具仍需联网并完成账号授权。

如果由 AI 助手执行，请只安装当前客户端。先检查现有安装，保留用户已有的插件、密钥和自定义技能。已有可用的连接时直接验证。

## Codex 与 Claude Code

将整个目录解压到长期保留的位置。在包含本说明和 `plugins/` 的目录打开终端，只执行自己客户端对应的一组命令。解压时须保留隐藏目录 `.agents` 与 `.claude-plugin`。以下示例使用 macOS 或 Linux。

### Codex

```sh
codex plugin marketplace add "$PWD"
codex plugin add bollovideo-staging@bollovideo-staging
```

### Claude Code

```sh
claude plugin marketplace add "$PWD"
claude plugin install bollovideo-staging@bollovideo-staging
```

如果已从其他来源登记同名市场，请检查来源，避免重复安装或覆盖。更新时保留原目录，待新版本验证成功后再切换来源。

## Claude 桌面版

在支持自定义插件的客户端，打开 Customize → Plugins，上传 `packages/` 下的 Claude 插件 ZIP。请勿上传整份离线包。

## WorkBuddy

优先复用已授权的 BolloVideo 测试版 连接器。需要单独安装技能时，将 `packages/` 下的 WorkBuddy 技能 ZIP 解压至当前用户的技能目录，保留 `bollovideo-staging/SKILL.md` 和 `bollovideo-staging/references/`。macOS 默认目录为 `~/.workbuddy/skills/`。

## 安装后的对话

安装助手继续按[连接检查](plugins/bollovideo-staging/skills/bollovideo-staging/references/connection.md)引导用户在客户端完成授权。若新工具尚未加载，请在新会话中发送「用 BolloVideo 测试版 检查账号连接，只验证素材读取权限，不展示素材或提交任务」。

只在受保护的 `list_assets` 返回有效列表后确认素材读取权限。公开能力查询不证明账号已连接。不要将密钥发到聊天中。
