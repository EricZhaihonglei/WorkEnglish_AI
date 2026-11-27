# 安全说明（摘要）

完整要求见《WorkEnglish_AI_开发计划与Agent执行规范_V1.1评审优化版.md》第 12 章；本文件记录实现现状。

## 已实现

- **密码**：Argon2id（argon2-cffi），禁止明文；密码修改吊销全部 Refresh Token 并审计。
- **会话（V1.1 A1）**：Access Token（JWT HS256，默认 20 分钟）由前端内存持有；Refresh Token（随机 48 字节，仅存 SHA-256 哈希）经 HttpOnly + Secure(生产) + SameSite=Lax Cookie（Path=/api/v1/auth）承载并**每次刷新轮换**，旧 Token 立即吊销（重放旧 Cookie 返回 401）。
- **授权**：所有业务查询带 `user_id` 归属过滤（防 IDOR）；跨用户访问一律 404（不泄露存在性）。
- **上传安全**：扩展名白名单 + 文件签名（魔数）双重校验 + 大小/数量/每日配额限制；随机 object key（不使用用户文件名拼路径）；下载经鉴权接口；SHA-256 去重。
- **AI 安全**：用户文档视为不可信数据（Prompt 中明确声明）；所有 AI 输出经 Pydantic 严格校验；引用做归属 + 内容匹配双重校验（S3）；API Key 仅存服务端；用量日志不含原文。
- **限流**：登录接口按 IP+邮箱限流（Redis 可用则 Redis，否则进程内）。
- **审计**：登录失败/改密/删除项目/删除文档写入 `audit_logs`（不含密码/Token/原文）。
- **日志**：JSON 结构化 + 请求 ID；不记录请求体、密钥、文档原文。
- **预算（V1.1 S7）**：用户级每日 AI Token 预算，超限返回 `AI_BUDGET_EXCEEDED`。

## 生产上线前必须完成

1. 设置强随机 `APP_SECRET_KEY`；`.env` 中 `LLM_PROVIDER=openai_compatible`（禁止 Mock）、`CELERY_TASK_ALWAYS_EAGER=false`。
2. PostgreSQL + Alembic 迁移（勿用 SQLite 自动建表）。
3. HTTPS（Nginx/Caddy）、数据库与对象存储备份、日志轮转。
4. 阶段 10 的完整安全复查（权限矩阵测试、Prompt 注入用例回归、依赖漏洞扫描）。
5. 隐私政策与用户协议（含第三方 AI 服务说明、备份保留窗口）。
