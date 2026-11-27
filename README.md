# WorkEnglish AI

基于真实工作项目上下文的技术英语学习平台（AI 驱动的职场/技术英语学习 Web SaaS）。

- 需求与规范：见《WorkEnglish_AI_开发计划与Agent执行规范_V1.1评审优化版.md》（唯一需求事实源）。
- 当前范围：**Release 1**（阶段 0～6）：注册登录 → 项目 → 文档上传/解析 → AI 项目理解 → 课程生成 → 练习 → AI 反馈。
- Release 2（阶段 7～9：AI 场景对话、个人词库与复习、学习报告）暂未实现，界面中会明确标注“规划中”，不会伪装完成。

## 技术栈

| 层 | 选型 |
|---|---|
| 前端 | Next.js (App Router) + React + TypeScript + Tailwind CSS + TanStack Query + React Hook Form + Zod |
| 后端 | Python + FastAPI + Pydantic v2 + SQLAlchemy 2.x + Alembic |
| 异步任务 | Celery + Redis（开发/测试可用 EAGER 模式内联执行） |
| 数据库 | PostgreSQL（本地快速体验可退化为 SQLite，自动建表） |
| 对象存储 | 本地存储适配器（默认）/ S3 兼容（MinIO） |
| AI | `LLMProvider` 适配层：`openai_compatible` 或 `mock`（仅测试/开发） |

## 目录结构

```text
workenglish-ai/
├── backend/          # FastAPI 服务 + Celery Worker + Alembic
├── frontend/         # Next.js 前端
├── docs/             # 构建状态、测试计划、安全说明等
├── sample-data/      # 演示与测试资料
├── docker-compose.yml
├── Makefile
└── .env.example
```

## 快速开始（本地开发）

### 1. 启动基础依赖（PostgreSQL / Redis / MinIO）

```bash
cp .env.example .env       # 按需修改；默认已可用本地适配器
make infra-up              # docker compose up -d postgres redis minio
```

> 没有 Docker 也可以直接进入下一步：后端默认使用 SQLite + 本地存储 + EAGER 任务模式，可零依赖体验主链路。

### 2. 后端

```bash
make backend-install       # 创建 .venv 并安装依赖（含 dev）
make db-upgrade            # Alembic 迁移（PostgreSQL）；SQLite 模式启动时自动建表
make backend-dev           # uvicorn http://localhost:8000  API 文档 /docs
# 另开终端：真实异步任务需要 Worker（EAGER 模式可跳过）
make worker-dev
```

### 3. 前端

```bash
make frontend-install      # npm install
make frontend-dev          # http://localhost:3000
```

## 环境变量

完整说明见 `.env.example` 注释。关键项：

- `DATABASE_URL`：默认 SQLite（快速体验）；完整部署使用 `postgresql+psycopg://...`。
- `LLM_PROVIDER`：`mock`（默认，仅开发/测试，输出确定性示例数据）/ `openai_compatible`（生产必须使用，配置 `LLM_BASE_URL`/`LLM_API_KEY`/`LLM_MODEL`）。
- `STORAGE_BACKEND`：`local`（默认）/ `s3`。
- 生产环境不得使用 Mock Provider 与默认密钥。

## 测试

```bash
make backend-test          # pytest：认证/项目/文档解析/AI 任务/权限隔离
make frontend-test         # next build 类型与编译检查
make e2e-test              # Playwright（首次需 npx playwright install chromium）
```

测试无需 Docker：SQLite（aiosqlite）+ 本地存储临时目录 + Celery EAGER + Mock LLM。

## 安全基线（摘要）

- Argon2id 密码哈希；Access Token 短期有效（默认 20 分钟），Refresh Token 经 HttpOnly + Secure + SameSite=Lax Cookie 轮换存储，修改密码吊销全部会话。
- 所有业务查询带 `user_id` 归属校验（防 IDOR）；文件下载鉴权；日志不记录密钥与文档原文。
- 用户文档作为不可信数据处理（Prompt 防注入）；AI 结构化输出经 Pydantic 校验 + 引用归属与内容匹配校验。
- 详见 `docs/SECURITY.md`。

## 文档

- `docs/BUILD_STATUS.md`：各阶段真实完成状态（先读这个，勿轻信任何未列出的功能）。
- `docs/TEST_PLAN.md`、`docs/SECURITY.md`、`docs/DEPLOYMENT.md`、`docs/DATABASE.md`、`docs/AI_PROMPTS.md`、`docs/API.md`。
