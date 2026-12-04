# 构建状态（BUILD_STATUS）

> 最后更新：2026-12-04 · 本次交付：**Release 2（阶段 0~10 全部实现）**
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
| 阶段 7 | AI 场景对话（会话/消息/多轮/结束总结五维评价/项目上下文） | ✅ 已完成（2026-12-04） |
| 阶段 8 | 个人词库与间隔复习（收藏/搜索/SM-2 调度/待复习/复习历史） | ✅ 已完成（2026-12-04） |
| 阶段 9 | 学习报告（overview/trends/weaknesses/progress，全部从原始记录复算） | ✅ 已完成（2026-12-04） |
| 阶段 10 | 安全审计/生产加固（admin 端点/账号删除/CI/解析器内存上限/AI 评估集/隐私政策） | ✅ 已完成（2026-12-04） |

## V1.1 修订项落实情况

| 编号 | 说明 | 状态 |
|---|---|---|
| S1 | MVP 拆分 R1（阶段 0~6）/R2（7~9） | ✅ R1 + R2 均已交付 |
| S2 | 长文档 Map-Reduce + 课程逐课生成/独立重试 | ✅ `ai_orchestration.py` |
| S3 | 引用 quote 与 chunk 内容匹配（精确+模糊） | ✅ `services/citation.py` |
| D1 | learning_plan_documents 关联表 | ✅ 模型/迁移 |
| D2 | vocabulary 唯一约束含可空 project_id | ✅ 业务层判重 + DB 唯一约束（`vocabulary.py` / 迁移 0002） |
| D3 | ai_jobs.idempotency_key（生成课程幂等） | ✅ |
| D4 | ai-summary 乐观锁（expected_version→409） | ✅ |
| A1 | Refresh Token HttpOnly Cookie 轮换 + 改密吊销全部会话 | ✅ |
| S4 | chunks 列表接口 / PATCH lessons / admin | ✅ 全部完成（`/admin/*` 已实现） |
| S5 | CI 流水线 | ✅ `.github/workflows/ci.yml`（backend pytest + frontend build + E2E） |
| S7 | 用户每日 AI Token 预算（AI_BUDGET_EXCEEDED） | ✅ |
| S8 | review_schedules (user_id, due_at) 显式索引 | ✅ 模型 + 迁移 0002 |
| S10 | 解析器页数 + 内存上限 | ✅ `parser_max_pages` + `enforce_parser_limits()` 强制 413 |

## 测试与验证（真实执行记录 · 2026-12-04）

- 后端 pytest：**43 passed**（认证/权限隔离/上传解析/PDF/项目理解/引用校验/课程生成/幂等/练习评分/Dashboard/Schema 约束 + 阶段 7~10 新增 9 个用例）。
  命令：`make backend-test`
- 前端 `next build`（含类型检查）：**通过**，15 个路由（新增 /conversations 页面，/vocabulary /reports 从占位改为真实功能）。命令：`make frontend-test`
- 浏览器 E2E（Playwright + 系统 Chrome）：
  - 注册→onboarding→dashboard；登录页渲染；R2 三页面可访问且无"规划中"角标。
  - 手动验证：对话创建/多轮/总结、词库添加/收藏/待复习/提交复习、报告渲染，均无 5xx。
- Python 冒烟：`backend/scripts/smoke_e2e.py`（R1 全链路）。

## 已修复的缺陷记录

1. **注册/登录表单 "Required" 假报错（2026-11-27）**：`ui.tsx` 的 `Input/Textarea/Select` 用 `forwardRef` 修复；Schema 加 `required_error` 中文兜底。
2. **`.next` 目录 dev/build 混用污染（2026-11-27）**：避免在 `next dev` 期间执行 `npm run build`。
3. **文件上传 FormData 为空导致 422（2026-11-27）**：`DocumentsPanel.tsx` 在清空 `input.value` 前先快照 `FileList`。
4. **侧边栏 /practice 断链 404（2026-12-04）**：补齐 `practice/page.tsx` 真实练习记录页。

## 已知限制 / 待办

1. **LLM Provider**：当前默认 `mock`（确定性演示数据）。接入真实模型：`.env` 设 `LLM_PROVIDER=openai_compatible` + Base URL/Key/模型名；评估集见 `docs/AI_EVALUATION.md`。
2. **JWT 密钥**：开发默认密钥仅限本地；生产必须设置强随机 `APP_SECRET_KEY`（≥32 字节）。
3. **邮箱验证**：注册不强制验证（`email_verified_at` 字段保留）。
4. **账号删除**：当前为软删除（停用 + 吊销会话）；物理清理关联数据需管理员按 `docs/DEPLOYMENT.md` 备份/删除流程执行。
5. **SQLite 模式**：仅用于本地快速体验/测试；生产使用 PostgreSQL + Alembic（`0002_release2.py` 已提供新表迁移）。
6. **Playwright E2E**：`frontend/e2e/` 提供冒烟 spec，CI 中已接入（需 Playwright 浏览器）。

## 交付物索引

- 部署/运维：`docs/DEPLOYMENT.md`（含备份/恢复/删除流程）
- 安全：`docs/SECURITY.md`
- AI 评估：`docs/AI_EVALUATION.md` + `docs/eval-cases.json`
- 隐私政策 / 用户协议：`docs/PRIVACY_POLICY.md` / `docs/TERMS_OF_SERVICE.md`（草稿，待法务审核）
- CI：`.github/workflows/ci.yml`
