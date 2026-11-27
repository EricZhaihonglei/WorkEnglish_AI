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

- 错误码示例：NOT_AUTHENTICATED / FORBIDDEN / NOT_FOUND / VALIDATION_ERROR / DOCUMENT_NOT_READY / SUMMARY_VERSION_CONFLICT / LLM_NOT_CONFIGURED / AI_BUDGET_EXCEEDED / RATE_LIMITED。
