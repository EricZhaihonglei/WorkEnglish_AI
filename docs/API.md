# API 说明

- 交互式文档：后端启动后访问 `http://localhost:8000/docs`（OpenAPI 3 自动生成，含请求/响应 Schema）。
- 统一响应：`{"data": ..., "meta": {"request_id": ...}, "error": null}`；错误时 `error: {code, message, details}`。
- 主要资源（前缀 `/api/v1`）：

| 组 | 路径 |
|---|---|
| Auth | POST /auth/register /login /refresh /logout /password/change，GET /auth/me |
| Profile | GET/PUT /profile，POST /profile/onboarding/complete |
| Dashboard | GET /dashboard/summary |
| Projects | CRUD /projects，POST /projects/{id}/analyze，PATCH /projects/{id}/ai-summary |
| Documents | POST/GET /projects/{id}/documents，GET /documents/{id}(/status/preview/chunks/download)，POST retry，DELETE |
| Jobs | GET /jobs/{id}，POST /jobs/{id}/retry |
| Plans | POST /learning-plans/generate（幂等），GET/PATCH/DELETE /learning-plans/{id} |
| Lessons | GET/PATCH /lessons/{id}，POST start /complete |
| Practice | POST /exercises/{id}/submit，GET /practice/records(/{id})，POST /practice/project-pitch |
| Conversations | POST/GET /conversations，GET/DELETE /conversations/{id}，POST /conversations/{id}/messages，POST /conversations/{id}/complete |
| Vocabulary | GET/POST /vocabulary，GET/PATCH/DELETE /vocabulary/{id}，POST /vocabulary/{id}/favorite |
| Reviews | GET /reviews/due，POST /reviews/{item_id}/submit，GET /reviews/history |
| Analytics | GET /analytics/overview(?days=)，GET /analytics/trends(?days=)，GET /analytics/weaknesses，GET /analytics/progress |
| Admin（需 role=admin） | GET /admin/users，GET /admin/stats，PATCH /admin/users/{id}/status |
| Account | DELETE /profile/account（body: {"confirmation":"DELETE"}），GET /profile/account/status |

- 场景对话约束：单会话最多 12 轮用户发言、4000 字/条、30 条/分钟；`system` 消息不通过 API 暴露；AI 只使用当前用户被授权的项目资料。
- 复习调度：SM-2 基础算法（again/hard/good/easy），`good` 首次间隔 1 天、第二次 6 天，之后按难度系数递增。
- 学习报告：所有数字从 `practice_records`/`learning_plans`/`lessons`/`vocabulary_items`/`review_*` 实时复算；无数据返回 `has_data: false`，不生成假数据。
- 错误码示例：NOT_AUTHENTICATED / FORBIDDEN / NOT_FOUND / VALIDATION_ERROR / DOCUMENT_NOT_READY / SUMMARY_VERSION_CONFLICT / LLM_NOT_CONFIGURED / AI_BUDGET_EXCEEDED / RATE_LIMITED / TURN_LIMIT_REACHED / CONVERSATION_ENDED / FILE_TOO_LARGE_FOR_PARSER。
