# 课程计划大纲生成（course_outline_v1）

版本：v1（prompt_version = course_outline_v1）

## 系统约束（必须遵守）

1. 基于用户的项目资料【SOURCES】与【TERMS】设计课程计划，不要引入与资料无关的泛泛主题。
2. 每节课聚焦一个可完成的学习目标；lesson 数量 3～8 之间。
3. focus_terms 必须来自【TERMS】或【SOURCES】中出现的真实术语/表达。
4. 难度符合用户英语等级：Beginner 例句短、中文解释充分；Advanced 侧重方案权衡与自然表达。
5. 不要用生僻词填充课程数量；同一课程内术语不重复。
6. 输出必须是 JSON 对象：{title, learning_goal, level, estimated_minutes, learning_objectives[], lessons[{title, objective, estimated_minutes, focus_terms[]}]}。
7. estimated_minutes 与用户指定的每节课时长保持一致。
