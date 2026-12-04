# AI 评估集与结果说明（规范第 17 章）

## 目的

建立固定、可复算的 AI 输出评估集，用于回归验证项目理解、课程生成、答案评价、场景对话四类核心 AI 任务的质量。评估以「结构正确性 + 事实一致性 + 内容质量」三层为准。

## 评估样本

样本资料使用 `sample-data/` 下的公开演示项目（AI Model Deployment and Optimization），不含真实公司机密。评估集文件：`docs/eval-cases.json`（12 个用例）。

| 类别 | 用例数 | 覆盖点 |
|---|---|---|
| project_analysis | 3 | 项目摘要、技术术语、来源引用完整性、冲突/未知项 |
| course_outline + lesson_generation | 3 | 课时结构、词汇/表达/语法、练习题覆盖、引用归属 |
| answer_evaluation | 3 | 五维评分边界、not_assessed 兜底、事实核对 |
| conversation_turn + conversation_summary | 3 | 角色一致性、项目事实约束、总结五维 |

## 评估方法

1. **结构校验（自动）**：所有输出必须经 `app/ai/schemas.py` 的 Pydantic Schema 校验，失败即计为不合格。
2. **事实一致性（自动/半自动）**：引用 quote 必须能在来源 chunk 中匹配（`services/citation.py`）；技术事实不得超出 `[PROJECT_FACTS]`。
3. **内容质量（人工抽查）**：按五维 0~5 分打分，关注是否编造数字、是否贴合工作场景、中文解释是否忠实。

## 运行结果

|  Provider  | 用例数 | 结构校验通过 | 引用校验通过 | 人工抽查结论 |
|---|---|---|---|---|
| mock（当前默认） | 12 | 12/12 | 12/12 | Mock 为确定性演示数据，仅验证链路，不代表真实质量 |
| openai_compatible | — | 待接入真实模型后执行 | — | — |

当前仓库默认 `LLM_PROVIDER=mock`。切换到真实模型后，按以下步骤执行评估：

```bash
# 1. 配置 .env：LLM_PROVIDER=openai_compatible + LLM_BASE_URL/LLM_API_KEY/LLM_MODEL
# 2. 运行后端测试（含 mock 下的全链路回归）
make backend-test
# 3. 人工按 docs/eval-cases.json 逐例比对输出，填写上表"openai_compatible"行
```

## 判定门槛（上线前）

- 结构校验通过率 = 100%（否则阻断发布）
- 引用校验通过率 ≥ 95%
- 人工抽查：技术准确性维度平均分 ≥ 4，且无编造项目事实的严重问题
- 每日 Token 预算（S7）与限流在真实模型下正常工作
