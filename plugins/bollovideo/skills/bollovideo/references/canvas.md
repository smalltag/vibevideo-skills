# 无限画布

先检查客户端是否支持画布授权，并确认当前账号可访问目标画布。若缺少授权，按[连接检查](connection.md)处理，未授权前停止画布操作。

1. 已有项目用 `canvas_find`、`canvas_open` 确认目标，重名时请用户选择。明确需要新项目才用 `canvas_create`。保存 `canvas_ref`，返回 `canvas_url`。
2. 用 `canvas_read_graph` 读节点与连线，`canvas_read_node` 查目标节点内容和版本。处理操作查 `canvas_get_operation_capabilities`，图像或视频生成查 `canvas_get_generation_options`。
3. 素材用 [素材和任务](transfers.md) 的画布流程。用 `canvas_create_text_node`、`canvas_update_text_node` 写分镜。用 `canvas_create_generation_node`、`canvas_update_generation_node` 保存各镜头配置。按需用 `canvas_add_reference_node_for_node`、`canvas_remove_reference_node_for_node` 调整指定参考关系。
4. 图片风格先 `canvas_search_style_library`，再 `canvas_add_style_reference_for_image_node`。视频特效先 `canvas_search_effect_library`，再 `canvas_add_effect_reference_for_video_node`。只使用已查到的条目。
5. 写入按工具要求提供 `operation_id` 和 `expected_version`。同一编辑重试沿用 `operation_id`，版本冲突时重读目标，仅补缺失改动。已保存草案与已生成素材分开汇报。
6. 对已保存的配方调用 `canvas_preflight`，展示模型、规格、余额和预计积分。用户确认后，用该预检的 `quote_id` 调用 `canvas_generate_content_for_node`。配方变化或报价过期须重新预检确认。用 `canvas_get_job` 查 `job_id`，完成后读节点并提供预览。多个镜头完成不能推断整片已合成。
