# 测试计划

## 分层

| 层 | 范围 | 命令 | 状态 |
|---|---|---|---|
| 单元 | 解析器/分段/引用校验/AI Schema 约束/规则评分 | `make backend-test`（含于 pytest） | ✅ |
| 集成（API） | 认证/权限隔离/项目/文档/任务/课程/练习/Dashboard | `make backend-test` | ✅ 34 passed |
| E2E 冒烟 | 运行中服务的完整学习链路 | 启动后端后 `.venv/bin/python backend/scripts/smoke_e2e.py` | ✅ |
| 浏览器 E2E | 登录→建项目→上传→课程（Playwright） | `make e2e-test`（需先 `npx playwright install chromium`） | ⏸ 脚本已备 |
| AI 质量回归 | 固定评估集 + 人工抽查（规范第 17 章） | 接入真实 LLM 后执行 | ⏸ 待真实模型 |

## 测试环境约定

- 无需 Docker：SQLite + 本地存储临时目录 + Celery EAGER + Mock LLM（`backend/tests/conftest.py`）。
- 权限隔离用例覆盖：跨用户访问项目/文档/任务均返回 404；伪造 PDF 被拒；重复上传去重。
