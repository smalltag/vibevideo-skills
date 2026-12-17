# 直接生成

1. 调用 `list_generation_capabilities`，operation 可选 image.generate、video.generate、music.generate。按返回的模式、参考素材限制、定价规则、模型和参数结构选择组合。若仅问能力，展示结果后停止。
2. 图片生成用 `generate_image`。用描述或参考图指定角色、场景和海报构图。
3. 视频生成先明确角色、动作和节奏。文生视频、首帧或首尾帧用 `generate_video`，先核对帧的顺序。需要多图、参考视频或参考音频时先查多参模式（`mode=multi_reference`），再用 `generate_multi_reference_video`，明确各参考对象的用途，按工具要求选择 family 或 model。
4. 音乐生成按片头或剧情需要描述情绪、乐器和速度，用 `generate_music`，不承诺人声、时长等未暴露参数。
5. 本地素材按[素材和任务](transfers.md)的直接生成通道处理。提交前按主说明确认。用 `get_generation_status` 查询原 `job_id`。queued 和 running 时按服务建议等待，succeeded 时检查产物，failed 或 `not_found` 时停止并说明。无可用产物不报告交付成功。
