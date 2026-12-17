# 连接检查

BolloVideo 测试版 通过 Streamable HTTP 连接 `https://mcp.staging.bollo.video/mcp`。优先复用已授权的服务。不要在聊天、公开配置、安装命令或网址中索取、保存或显示密钥。

## 安装后的对话

1. 检查当前宿主的 BolloVideo 测试版 工具。Codex 可用 `codex mcp list` 查看 `bollovideo-staging` 状态，Claude 检查插件与连接器，WorkBuddy 复用 BolloVideo 测试版 连接器。
2. 如需授权，引导用户在客户端完成。Codex 可用 `codex mcp login bollovideo-staging`，浏览器确认由用户完成。遇到 `Dynamic client registration not supported` 时停止重复登录，提示客户端自动注册未获支持。
3. 已授权且用户要求检查账号时，按客户端权限提示调用一次 `list_assets`，参数为 `{"page":1,"page_size":1}`。有效列表即使为空也说明素材读取权限可用。只汇报结果，不展示素材内容。不要用生成任务做测试。
4. 若只有 `tools/list` 或 `list_generation_capabilities` 成功，只能说明服务可达。工具不可见时检查是否需要新建会话。401 检查凭证，403 检查权限，MCP 会话 404 时重新连接，429 遵守 Retry-After。

## Codex 已有个人 Key 时

仅在对应环境已开通个人 Key 时使用。由用户通过本机安全设置让 Codex 进程读取 `VIBEVIDEO_STAGING_API_KEY`。用户允许修改配置后，在 Codex 的 `config.toml` 中合并以下条目，保留其他配置，不重复声明同名服务。

```toml
[mcp_servers.bollovideo-staging]
url = "https://mcp.staging.bollo.video/mcp"
bearer_token_env_var = "VIBEVIDEO_STAGING_API_KEY"
```

重启 Codex 后继续只读验证。测试 Key 只用于对应的测试地址，不发往上面的线上服务。
