@AGENTS.md

## Claude Code 专属补充

- 用 harness-* skill 分工执行：写码 `harness-python-dev`、补测试 `harness-testing`、debug `harness-debug`；调 skill 前先声明任务类型（强制检查点）
- 真实端点验证消耗额度：单批 ≤10 例、重跑 ≤2 轮，超出先问
- 评估结论必须带证据：引用 `evals/reports/` 的报告节 + 原文片段，只给分不给证据视为无效评估
- 本仓库不是 git 仓库：需要版本管理时先问用户是否 `git init`
