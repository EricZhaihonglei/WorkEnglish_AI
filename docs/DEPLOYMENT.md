# 部署

## 本地开发

```bash
cp .env.example .env          # 默认 SQLite + 本地存储 + EAGER 任务 + Mock LLM，可直接体验
make backend-install && make backend-dev
make frontend-install && make frontend-dev
# 访问 http://localhost:3000
```

## 完整基础设施（PostgreSQL/Redis/MinIO）

```bash
make infra-up                 # docker compose up -d postgres redis minio
# 编辑 .env：DATABASE_URL 指向 PostgreSQL，CELERY_TASK_ALWAYS_EAGER=false，LLM_PROVIDER=openai_compatible
make db-upgrade
make worker-dev               # 另开终端
```

## 生产（单机或容器）

1. 配置强随机 `APP_SECRET_KEY`、数据库、S3、真实 LLM（`LLM_PROVIDER=openai_compatible`）。
2. `docker compose --profile app up -d --build`（api/worker/web，EAGER 已在 compose 中强制 false）。
3. 执行 `make db-upgrade`；配置 HTTPS 反代；开启备份与日志轮转。
4. 上线前完成 `docs/SECURITY.md` 的“生产上线前必须完成”清单。

## 管理员/演示账号

- 演示数据：`sample-data/`（人工编写的演示资料，测试用）。
- MVP 不提供公开注册管理员的入口；如需 admin，请通过受控脚本将 `users.role` 更新为 `admin`（无对应 API）。
