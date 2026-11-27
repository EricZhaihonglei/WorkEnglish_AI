# 构建状态（BUILD_STATUS）

> 最后更新：2026-11-26 · 本次交付：**Release 1（V1.1 修订版阶段 0~6）**
> 规则：本文件只记录真实完成状态。任何未在本文件标注“已完成”的功能都不要当作可用。

## 总览

| 阶段 | 内容 | 状态 |
|---|---|---|
| 阶段 0 | 工程基线（Monorepo/Docker Compose/Alembic/日志/错误规范/测试） | ✅ 已完成 |
| 阶段 1 | 注册/登录/Refresh 轮换/改密吊销/档案/Onboarding | ✅ 已完成 |
| 阶段 2 | 项目 CRUD + Dashboard 聚合 | ✅ 已完成 |
| 阶段 3 | 文档上传（类型/签名/大小校验）+ 本地存储 + Celery 异步解析 + 分段来源定位 | ✅ 已完成 |
| 阶段 4 | LLMProvider 抽象（openai_compatible + mock）+ Map-Reduce 项目理解 + 引用归属与内容双重校验 | ✅ 已完成 |
| 阶段 5 | 课程生成（大纲→逐课，独立重试，失败不保存半成品）+ D3 幂等 + D1 关联表 | ✅ 已完成 |
| 阶段 6 | 练习（客观题规则评分/主观题 AI 五维评分）+ 练习历史 + D4 摘要乐观锁 | ✅ 已完成 |
| 阶段 7 | AI 场景对话 | ❌ 未实现（Release 2，界面已标注“规划中”） |
| 阶段 8 | 个人词库与间隔复习 | ❌ 未实现（Release 2） |
| 阶段 9 | 学习报告 | ❌ 未实现（Release 2） |
| 阶段 10 | 安全审计/生产加固 | ⚠️ 部分完成（见下） |

## V1.1 修订项落实情况

| 编号 | 说明 | 状态 |
|---|---|---|
| S1 | MVP 拆分 R1（阶段 0~6）/R2（7~9） | ✅ 按 R1 交付 |
| S2 | 长文档 Map-Reduce + 课程逐课生成/独立重试 | ✅ `ai_orchestration.py` |
| S3 | 引用 quote 与 chunk 内容匹配（精确+模糊） | ✅ `services/citation.py` |
| D1 | learning_plan_documents 关联表 | ✅ 模型/迁移 |
| D2 | vocabulary 唯一约束 NULLS NOT DISTINCT | ⏸ R2 实现词库时落实 |
| D3 | ai_jobs.idempotency_key（生成课程幂等） | ✅ |
| D4 | ai-summary 乐观锁（expected_version→409） | ✅ |
| A1 | Refresh Token HttpOnly Cookie 轮换 + 改密吊销全部会话 | ✅ |
| S4 | chunks 列表接口 / PATCH lessons / admin | ✅ chunks+lessons 编辑；⏸ admin 端点（MVP 保留角色字段，无 API） |
| S5 | CI 流水线 | ⚠️ 未建 GitHub Actions（本地命令齐备：make backend-test / frontend-test） |
| S7 | 用户每日 AI Token 预算（AI_BUDGET_EXCEEDED） | ✅ |
| S10 | 解析器页数限制（PARSER_MAX_PAGES） | ✅；内存限制未强制（标注为限制） |

## 测试与验证（真实执行记录）

- 后端 pytest：**34 passed**（认证/权限隔离/上传解析/PDF/项目理解/引用校验/课程生成/幂等/练习评分/Dashboard/Schema 约束）。
  命令：`make backend-test`
- 前端 `next build`（含类型检查）：**通过**，14 个路由。命令：`make frontend-test`
- 端到端冒烟（对运行中的服务执行）：**通过**。
  注册→项目→上传解析→AI 项目理解（引用验证 8 条）→课程生成 3 课→客观题+AI 反馈→Dashboard。
  命令：启动后端后运行 `.venv/bin/python backend/scripts/smoke_e2e.py`
- 浏览器 E2E（Playwright + 系统 Chrome，channel="chrome"）：**3 passed**。
  覆盖：登录页渲染、注册→onboarding→dashboard 完整链路。命令：`make e2e-test`（需后端与前端同时在跑）。

## 已修复的缺陷记录

1. **注册/登录表单 "Required" 假报错（2026-11-27 修复）**：`ui.tsx` 的 `Input/Textarea/Select` 未用 `forwardRef`，React 18 下 RHF 的 `register()` ref 无法挂载到 DOM → 提交时读不到输入值 → Zod 对 `undefined` 报默认英文 "Required"。修复：三个控件改为 `forwardRef`；登录/注册 Schema 增加 `required_error` 中文兜底。
2. **`.next` 目录被 dev/build 混用污染**：`next dev` 运行期间执行 `npm run build` 会使 dev 服务的 chunk 全部 404（页面无法交互）。注意：二者不要并行；已通过清理重建解决。

## 已知限制 / 待办

1. **LLM Provider**：当前默认 `mock`（确定性示例数据，仅开发/测试）。接入真实模型：`.env` 设 `LLM_PROVIDER=openai_compatible` + Base URL/Key/模型名，重启即可；代码无需改动。
2. **JWT 密钥**：开发默认密钥仅限本地；生产必须设置强随机 `APP_SECRET_KEY`（≥32 字节）。
3. **邮箱验证**：MVP 注册不强制验证（`email_verified_at` 字段保留）。
4. **admin 角色**：字段保留但无管理端点（S4 决策）；如需请补 `/admin/*`。
5. **CI**：建议补充 GitHub Actions（lint + backend-test + frontend build）。
6. **Playwright E2E**：`frontend/e2e/` 提供冒烟 spec，需先 `npx playwright install chromium`。
7. **SQLite 模式**：仅用于本地快速体验/测试；生产使用 PostgreSQL + Alembic（compose 已配）。
8. **文件删除**：文档删除已实现（存储清理在后台任务）；项目删除为级联硬删除 + 存储清理 + 审计日志。

## 下一步（按优先级）

1. 接入真实 LLM 并按第 17 章建立 AI 回归评估集。
2. 阶段 7~9（R2）：场景对话 → 词库/复习（落实 D2）→ 学习报告。
3. GitHub Actions CI + Playwright E2E 接入。
4. 阶段 10 安全加固复查（限流压测、备份演练、日志脱敏抽查）。
