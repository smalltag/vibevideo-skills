# 技能广场

先用 `list_skills` 核对可用技能、版本、流程和素材要求。仅询问能力时介绍匹配项即可。目录中没有对应技能时说明限制。

- 参考视频复刻选 `video-breakdown-recreation`。收集参考视频，明确要保留的镜头、节奏和需要替换的内容。
- 数字人口播选 `digital-human-product-spokesperson`。收集商品图和卖点，确认口播语言与文案，不自行添加功效承诺。

按[素材和任务](transfers.md)上传本地素材。用目录返回的 `skill_id` 和 `skill_revision` 调用 `start_skill`，通过 `user_input` 传达要求，有素材时附上 `attachment_asset_ids`。涉及付费时先按主说明确认。

- `chat` 流程用 `get_skill_state` 查询原 `run_id`。遇到追问或待确认方案时展示给用户，收到回复后用原 `thread_id` 调用 `resume_skill`。
- `handoff` 流程在启动前请用户从 `launch_options` 中选择，首次提交时带上 `launch_option` 和素材。返回 `session_url`，引导用户在网页完成素材映射和规格确认。此时只报告分析进度。

继续已有会话时用 `get_skill_history` 核对进度，不重复启动。只交付服务实际返回的产物。
