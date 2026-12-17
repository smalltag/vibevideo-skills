# BolloVideo Skills · 测试环境

此分支仅供 [staging.bollo.video](https://staging.bollo.video) 测试账号使用。插件 `bollovideo-staging` 连接 `https://mcp.staging.bollo.video/mcp`。请勿使用生产凭证。

[在线安装与授权](INSTALL.md) · [下载离线包](https://bollo-staging.jiangsu-10.zos.ctyun.cn/public/vibevideo-skills/0.1.0-preview.4/vibevideo-0.1.0-preview.4.zip) · [离线安装说明](OFFLINE.md) · [SHA-256](https://bollo-staging.jiangsu-10.zos.ctyun.cn/public/vibevideo-skills/0.1.0-preview.4/SHA256SUMS)

## Codex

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

此分支的插件与离线包由 [main 的 88a1fb7](https://github.com/smalltag/vibevideo-skills/tree/88a1fb7) 生成，版本为 `0.1.0-preview.4`。请在 main 维护源码，不要将分发产物合回主分支。
