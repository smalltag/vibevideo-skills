# BolloVideo Skills · 测试环境

此分支仅供 [staging.bollo.video](https://staging.bollo.video) 测试账号使用。插件 `bollovideo-staging` 连接 `https://mcp.staging.bollo.video/mcp`。请勿使用生产凭证。

[在线安装与授权](INSTALL.md) · [下载离线包](https://bollo-staging.jiangsu-10.zos.ctyun.cn/public/vibevideo-skills/0.1.0-preview.6/vibevideo-0.1.0-preview.6.zip) · [离线安装说明](OFFLINE.md) · [SHA-256](https://bollo-staging.jiangsu-10.zos.ctyun.cn/public/vibevideo-skills/0.1.0-preview.6/SHA256SUMS)

## Codex

Windows、macOS 和 Linux 桌面版 Codex 安装后，打开[账号连接页](https://staging.bollo.video/zh/skills/authorize?platform=codex)，点击「复制连接指令」，在 5 分钟内回到自己的 Codex 对话中粘贴并发送。指令仅可使用一次，请勿转发。凭据保存在 Windows 凭据管理器、macOS 钥匙串或 Linux 桌面密钥库中。Windows 使用系统自带的 PowerShell 5.1。macOS 和 Linux 使用系统或 Codex 自带的 Python 3.9+，Linux 还需要已解锁的 Secret Service 和 libsecret。

```sh
codex plugin marketplace add https://github.com/smalltag/vibevideo-skills.git --ref staging
codex plugin add bollovideo-staging@bollovideo-staging
```

## Claude Code

```sh
claude plugin marketplace add https://github.com/smalltag/vibevideo-skills.git#staging
claude plugin install bollovideo-staging@bollovideo-staging
```

Claude 桌面版及 WorkBuddy 请参阅[离线安装说明](OFFLINE.md)。WorkBuddy 需要独立的测试连接器。安装后按[连接检查](plugins/bollovideo-staging/skills/bollovideo-staging/references/connection.md)验证素材读取权限。

## 同步主线

[main](https://github.com/smalltag/vibevideo-skills/tree/main) 维护插件和构建代码。当前测试包为 `0.1.0-preview.6`，由 [main 提交 d58f65c](https://github.com/smalltag/vibevideo-skills/tree/d58f65c7f760f620c5daed0dd59a8c149813c5ea) 生成。

新增功能的分支使用 `feature/<简短描述>`，例如 `feature/skills-account-linking`。修复问题的分支使用 `fix/<简短描述>`，例如 `fix/skills-staging-sync`。

1. 从最新 `origin/staging` 新建同步分支，执行 `git merge --no-ff --no-commit origin/main`。保留两个分支的历史。
2. 在同一份 `origin/main` 的干净副本中运行 `python3 -m scripts.publish_check --env staging`。构建程序统一设置测试 MCP 地址、授权站点、插件标识、密钥命名空间和下载地址。
3. 用 `dist/staging/<版本号>/git/` 的完整内容解决分发文件冲突，包括隐藏目录、移除的文件和启动器权限。分发目录外只保留本说明、`.gitignore` 和 `.github/workflows/staging-sync.yml`。源码、测试和构建工具留在主线。
4. 向 `staging` 提交 PR。CI 会检查主线提交是否已合入，以及市场文件与主线构建结果是否一致。合入时选择 **Create a merge commit**，压缩或变基会丢失主线合并关系。不要把测试环境的配置合回 `main`。
