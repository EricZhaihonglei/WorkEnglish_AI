# AI Prompt 管理

- 模板位置：`backend/app/ai/prompts/`，版本化文件名（`*_v1.md`）。
- 当前版本：project_analysis_batch_v1 / project_analysis_v1 / course_outline_v1 / lesson_generation_v1 / answer_evaluation_v1。
- 修改 Prompt 必须升版本号，并按规范第 17 章跑回归评估集；`ai_usage_logs` 记录每次调用的 prompt_version。
- 系统约束（防注入、不编造事实、unknown 状态、来源逐字引用）已写入每个模板的“系统约束”节。
- 编排逻辑：`backend/app/services/ai_orchestration.py`（Map-Reduce 与逐课生成见 V1.1 S2）。
