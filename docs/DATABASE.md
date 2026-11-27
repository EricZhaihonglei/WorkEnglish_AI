# 数据库

- 模型定义：`backend/app/models/`；初始迁移：`backend/alembic/versions/0001_initial.py`。
- 生产：PostgreSQL（JSONB/UUID 原生），执行 `make db-upgrade`。
- 本地快速体验/测试：SQLite 启动时自动建表（`create_all_if_sqlite`），无生产语义。
- 关键设计：用户私有表均带 `user_id`；`ai_jobs.idempotency_key` 唯一（D3）；`projects.ai_summary_version` 乐观锁（D4）；`learning_plan_documents` 关联表（D1）；`document_chunks` 按 (document_id, chunk_index) 唯一。
- API 文档：启动后端后访问 `/docs`（OpenAPI 自动生成）。
