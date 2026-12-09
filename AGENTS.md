# AGENTS.md

给 AI 编码助手的常驻指令：只写猜不到或容易做错的事。

## 项目定位

把 Claude Code skill `image-cot-gen` 的文生图提示词方法论封装成可分发的 CLI。
输入诉求 → 关键词路由 6 模式 → OpenAI 兼容端点 → 严格 JSON 契约解析 → 质量门控 → 交付 md/txt/json。
Python ≥3.11，运行时依赖仅 typer / rich / httpx / pydantic，命令名 `image-prompt`。
分层即理念：**方法论在 skill，执行在 CLI tool**——skill 是唯一事实源，本仓库是其派生与封装。

## 角色与权限边界

- 可改：`src/`、`tests/`、`tools/`、`evals/`、`e2e_tests/`、`docs/`、`README.md`
- 不可手改：`src/image_prompt_cli/prompts/mode-*.md`、`src/image_prompt_cli/examples/`——派生产物。唯一改法：改 `~/.claude/skills/image-cot-gen` → 跑 `python3 tools/sync_prompts.py`
- 例外：`prompts/base.md` 是 CLI 自有层可直改；`prompts/subject-dimensions.md` 以 skill 为源
- 禁止引入：langchain / chromadb / onnxruntime / torch（rag 已降级为 BM25 词法检索）
- 不做：自动出图、WebUI、模型微调、图像编辑
- 不主动 `git commit` / `push`，除非明确要求

## 铁律

- 单一职责：一个文件一个职责，源码文件 ≤300 行（软规则），超了先想拆分
- 简洁编码：用语言特性（dataclass / pydantic / 推导式）；删防御性反射——模块内部不做 `getattr`/`isinstance` 兜底，契约漏洞修上游
- 不打补丁：拒绝"先跳过 / 留给下次 / 最简路径"；每次任务从粗到细分阶段完成
- 渐进式：一次任务只内聚一个职责，不大水漫灌
- 文档整洁：只写可执行规则；注释是结论，不记录推理过程
- 不重复造轮子：优先语言与生态的成熟方案
- 评估资产分工：`tests/` 离线管功能、`evals/` 研究评估、`e2e_tests/` 交付验收；评估结论只有达到门槛（见 `evals/README.md`）才允许改提示词包——不为提高分数调参
- e2e 断言读产物不读实现：断言基于 `e2e_workspace/` 的交付物与 `response_raw.txt`，改 CLI 内部不会让断言跟着漂移
- 入库产物脱敏：写产物前用 `tools/local_paths.py` 把本机绝对路径换成 `<repo>`；`tests/test_artifacts.py` 守门，不得出现用户主目录路径

## 架构边界（改代码前必读）

| 规则 | 原因 |
|---|---|
| 环境变量名只在 `env.py` 定义；`.env` 只在 `config.py` 解析 | 核心层只认环境变量 |
| ".env 同目录" = 可执行文件所在目录（`sys.argv[0]` 的目录） | 同时覆盖 PyInstaller onedir 与源码运行 |
| 端点调用走裸 httpx `trust_env=False` | 环境代理端口常失效；langchain 的 transport 会绕过 httpx timeout |
| 400 分流：`invalid reasoning_effort` 必须报错，其余字段去掉重试 | 把"取值被拒"当"字段不认"会静默丢掉用户意图 |
| 降级掉的字段记入 `meta.dropped_fields` 并终端提示 | 意图丢失必须可见 |
| 门控两级：fail 阻断交付、warn 只告警 | 超 4000 字符只提醒不重写（源方法论规则） |
| `sections` 恒 5 项，段落名不做白名单 | 段名按主体类型自适应，"橘猫""拉面"都是合法主体段名 |
| 段名别名归一只覆盖中文同义词 | 输出语种跟随输入，英文段名不得被改写回中文 |
| 模式文件保持环境中立 | 不写 CLI 不存在的动作与跨文档指代；CLI 适配只在同步脚本改少数几行 |
| 输出解析只走 `parse_json_object` | 剥 `<think>` 与围栏 + 括号兜底；结构违约重试 1 次 |
| `tests/` 必须离线 | 打真实端点的验证放 `evals/`（研究评估）与 `e2e_tests/`（交付验收） |

详细契约（按需读）：
- @docs/constraint/cli-contract.md — 参数、默认值、产物布局、退出码
- @docs/constraint/llm-contract.md — 端点调用、降级链、错误分类
- @docs/constraint/prompt-pack.md — 提示词包来源、路由决策、维度表、评估门槛

## 常见任务思维链

- 改提示词行为：改 skill → `tools/sync_prompts.py` → `pytest -q` → 达评估门槛则 `evals/run.py` 前后对比 → 更新 prompt-pack.md
- 改端点行为：`llm/client.py` → 降级链补分支 → 假 transport 单测 → 更新 llm-contract.md
- 新增 CLI 参数：`models.RequestSpec` → `cli.py` → `pipeline/run.py` 串参 → `request.json` 回显 → 更新 cli-contract.md
- 新增评估用例：`evals/cases.json` 写明 `focus`（想暴露什么缺陷）→ 单独跑该例 → 达门槛才改包
- 新增验收样本：`e2e_tests/matrix.json` 加一条 → `e2e_tests/run_e2e.py --only <id>` → 产物与 `summary.json` 随仓库入库
- 改门控：`checks.py` → 同步 prompt-pack.md 门控表 → 回归 `tests/test_checks.py`

## 命令

```bash
.venv/bin/python -m pytest -q                                     # 全量离线测试
.venv/bin/python -m pytest -q tests/test_client.py                # 单文件
.venv/bin/python tools/sync_prompts.py                            # skill → 提示词包（单向）
.venv/bin/python tools/package.py                                 # PyInstaller 单目录 + zip
.venv/bin/image-prompt --workspace /tmp/ws --input "…" --dry-run  # 免额度看路由与提示词
MY_OPENAI_MODEL_NAME=MiniMax-M4 .venv/bin/python evals/run.py --batch batchN      # 真实端点跑批
.venv/bin/python evals/run.py --only <case-id>                    # 只跑单个用例
MY_OPENAI_MODEL_NAME=MiniMax-M4 .venv/bin/python e2e_tests/run_e2e.py           # e2e 验收（41 例矩阵）
.venv/bin/python e2e_tests/run_e2e.py --only <case-id>                          # 单例验收
```

## 编码规范

- 公开 API 必须类型注解；包带 `py.typed`
- docstring 一句话结论；中文注释与文档，标识符英文
- 错误分层：`ConfigError`/`RunError`（参数）→ `LLMUnsupportedOption`（配置不兼容）→ `LLMError` 族（调用）；CLI 层映射退出码 2/3/4/1
- 测试纯 pytest 函数式；离线 e2e 用假 httpx transport，fixture 放 `tests/conftest.py`

## Gotchas（本项目特有坑）

- 端点常态是 MiniMax-M4：恒定推理，`thinking:{"type":"disabled"}` 会 400；`reasoning_split` 必须 true 或省略；采样温度固定 1——不要加 temperature 开关
- 样本库是英文：multi-shot / few-shot 产出跟随样本语种；rag 对中文诉求检索不到就随机抽样 3 份
- 输出语种跟随输入语种：`pipeline/language.py` 判定后把语种指令追加在 system prompt 末尾；英文诉求下 5 个段名也是英文（`models.py` 别名表只归一中文同义词，不得把英文段名改写回中文）
- md 交付物的三个二级标题恒为中文（CLI 文档骨架固定），与产出语种无关
- `MY_OPENAI_MODEL_NAME` 是用户环境变量，会变（M3→M4）；代码与测试不得硬编码模型名
- 推理 token 计入输出预算：`max_tokens=32768` 是为高 effort 留的，别改小
- 同秒同模式重复运行：run 目录自动加序号；同名交付物自动加 `-2`，不覆盖

## 目录结构

```
src/image_prompt_cli/
  env.py config.py models.py     # 契约层：变量名、配置解析、数据模型
  naming.py workspace.py         # 文件名模板、落盘结构
  modes/                         # 注册表 + 关键词路由
  prompts/                       # 提示词包（派生）+ base.md（自有）+ subject-dimensions.md
  examples/library/              # 68 份样本（派生）
  llm/client.py                  # httpx 客户端 + 降级链
  pipeline/                      # assemble / parse / render / checks / retrieval / samples / consistency / run
  cli.py                         # 参数层
tools/                           # sync_prompts / package / placeholder_art
evals/                           # 研究评估：用例 + 跑批 + 报告（打真实端点）
e2e_tests/                       # 交付验收：41 样本矩阵 + 12 条断言 + fixtures
e2e_workspace/                   # 验收产物（交付物 + result.json + summary.json），随仓库入库
tests/                           # 离线 pytest
docs/constraint/                 # 契约文档
```

## 输出规范

- 回复用中文，术语保留英文
- 结果如实：测试失败贴输出，跳过就说跳过
- 改动说明用极简列表，默认不解释为什么

## 歧义处理

- 涉及契约变更（参数、输出结构、门控语义、退出码）→ 先问，或先在 `docs/constraint/` 立契约再动手
- 实现细节歧义 → 自己定，选与现有风格一致的那条，回复里一句话说明
- 提示词方法论歧义 → 以 skill 为准；skill 内部矛盾按多数派取舍并在 prompt-pack.md 留痕
