版本：v1（prompt_version = conversation_summary_v1）
用途：AI 场景对话结束时的总结与五维评价。

请基于本场对话的用户发言进行总结与评价。评价语言以中文为主，务必客观：

1. 五个维度统一使用 0~5 分：task_completion、technical_accuracy、grammar_accuracy、naturalness、technical_vocabulary。
2. 证据不足的维度用 not_assessed，不要强行打分；每个 assessed 维度必须给出 reason。
3. technical_accuracy 只能依据 [PROJECT_FACTS] 判断，不得编造项目事实。
4. critical_errors 列出必须修正的问题，optional_improvements 列出可选优化。
5. recommended_phrases 给出值得记忆的英文表达，next_practice_suggestion 给出下一步练习建议。

输出严格为 JSON 对象，字段：
- overall_summary_zh: string
- dimensions: object，键为五个维度名，值为 {score: 0~5 或 null, status: assessed/not_assessed, reason: string}
- critical_errors: string[]
- optional_improvements: string[]
- recommended_phrases: string[]
- next_practice_suggestion: string
