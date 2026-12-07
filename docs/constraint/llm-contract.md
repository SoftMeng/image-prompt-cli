# LLM 契约

## 端点调用

裸 httpx，不依赖 langchain。

- 客户端：`httpx.Client(trust_env=False)`——环境里的 `http_proxy`/`all_proxy` 常指向失效端口，走代理只会换来连接错误
- 请求体：`model` / `messages` / `max_tokens` / `response_format{"type":"json_object"}` / `reasoning_effort` / `reasoning_split`
- 端点 URL：按 `base + /chat/completions` → `base + /v1/chat/completions` 顺序尝试，第一个返回 404 就切换下一个，并在进程内记住可用形态

## 思考深度

| 字段 | 取值 | 说明 |
|---|---|---|
| `reasoning_effort` | `low` / `medium` / `high` / `xhigh` / `max` / 不发送 | 缺省 `low`。`none` 档不发送该字段（M3 等不需要此参数的端点）。实测 MiniMax-M4 / M3 接受并严格校验前五个值，非法值返回 400 |
| `reasoning_split` | `true` | 推理内容进 `reasoning_content`，`content` 不再带 `<think>` 前缀，JSON 解析更干净。M4 必须为 true 或省略，传 false 返回 400 |

不传 `reasoning_effort` 时模型按最大深度思考——显式传 `low` 是真实的成本与时延杠杆。同题实测（M4）：`low` 13.6s / 451 字符，`max` 44.4s / 610 字符。

**模型差异（M4 与 M3/M2）**：M4 恒定推理，`thinking: {"type": "disabled"}` 返回 400；M4 的采样温度固定为 1，本客户端不发送 `temperature`。若将来要加温度开关，M4 上会被拒，需走降级链。

输出预算 `max_tokens` 默认 **32768**：推理 token 计入输出预算，高 effort 下 8192 可能被推理吃满导致正文截断。响应 `finish_reason == "length"` 时抛明确错误（提示被截断），而不是让解析器报"未找到 JSON"。

## 降级链

按序降级，每级最多触发一次：

| 顺序 | 触发 | 动作 |
|---|---|---|
| 0 | 400 且消息含 `invalid reasoning_effort` | **不降级**，抛 `LLMUnsupportedOption` → 退出码 2（端点不接受该取值，不是调用故障） |
| 1 | 400 且消息含 `response_format` | 去掉该字段重试 |
| 2 | 400 且消息含 `temperature` | 去掉该字段重试 |
| 3 | 400 且消息含 `max_tokens` | 去掉该字段重试 |
| 4 | 400 且消息含 `reasoning_effort` / `reasoning_split`（非 invalid） | 去掉该字段重试，并在终端提示"已降级" |
| 5 | 404 | 换候选 URL |
| 6 | 429 / 消息含 ratelimit | 指数退避重试 |
| 7 | 5xx | 指数退避重试 |

400 消息里出现额度语义（2056、用量上限、quota、余额不足）直接判为额度耗尽，不降级。

被降级掉的字段名记入 `meta.dropped_fields`——用户意图丢失必须可见。

## 错误分类

| 情形 | 异常 | 退出码 |
|---|---|---|
| 401 / 403 | `LLMUnavailable` | 3 |
| 额度耗尽 | `LLMUnavailable` | 3 |
| 端点拒绝 `reasoning_effort` 取值 | `LLMUnsupportedOption` | 2 |
| 输出被 `max_tokens` 截断 | `LLMError` | 1 |
| 请求超时 | `LLMTimeout` | 4 |
| 其他非 2xx | `LLMError` | 1 |

## 响应解析

- 推理模型的思考段（成对 `<think>…</think>` 与未闭合 `</think>`）先剥离
- 再剥 ` ```json ` 围栏
- 直接 `json.loads`；失败则按首个 `{` 到末个 `}` 截取后解析
- 仍失败 → 结构校验失败 → 带纠正提示重试 1 次

## 配置来源

逐个变量取值，环境变量优先，缺失的回落 `.env`：

1. 环境变量 `MY_OPENAI_PROXY_URL` / `MY_OPENAI_API_KEY` / `MY_OPENAI_MODEL_NAME`
2. `.env` 文件，候选顺序：显式 `--env-file` → 可执行文件同目录 → 当前工作目录
3. 三者缺任一 → 配置错误，退出码 2

思考深度单独解析（`resolve_reasoning_effort`）：命令行 `--reasoning-effort` → 环境变量 `MY_REASONING_EFFORT` → `.env` 同名变量 → `low`。取值不在 `low/medium/high/xhigh/max/none` 内 → 配置错误，退出码 2；`none` 解析为 `None`，请求体不含该字段，`request.json`/`meta` 回显 `null`。
