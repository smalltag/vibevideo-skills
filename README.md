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

此分支的插件与离线包由[源码 04c83ed](https://github.com/smalltag/vibevideo-skills/tree/04c83ed00798b4651704f2db8aebdc9322bc45ea)运行 `python3 -m scripts.publish_check --env staging` 生成，版本为 `0.1.0-preview.6`。请在 main 维护源码，不要将分发产物合回主分支。
