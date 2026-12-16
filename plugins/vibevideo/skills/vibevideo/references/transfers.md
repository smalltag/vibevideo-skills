# 素材和任务

上传前确认用户指定的文件，检查大小、类型和访问权限。仅按预签名响应指定的 URL、方法和请求头上传该文件，不把 MCP 凭证带到存储服务，不回显签名参数。客户端无文件上传能力时明确提示。

- 直接生成用 `create_generation_upload` → PUT → `complete_generation_upload`。按原样回传 `kind` 和 `upload_ref`，使用完成校验后的素材 URL。结果用 `get_generation_status`。
- 画布用 `canvas_presign_upload` → PUT → `canvas_finalize_upload` → `canvas_create_node_by_attachment`。`attachment_id` 只能用于同一画布。结果用 `canvas_get_job`。
- 只有用户已有对应 Skill 会话且客户端提供工具时，才走会话素材流程 `create_upload_ticket` → PUT → `complete_upload`。保留原上传回执与 `asset_version_id`，在同会话内用 `get_upload_status` 查票据。既有 `run_id` 用 `get_skill_state` 查进度。不得把会话票据当作直接生成或画布输入。
