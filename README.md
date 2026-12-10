<div align="center">

# image-prompt-cli

**把 `image-cot-gen` skill 变成一条命令 —— 输入诉求，产出可直接投喂文生图模型的提示词文档。**

[![Version](https://img.shields.io/badge/version-0.2.0-6366f1?style=flat-square)](https://github.com/SoftMeng/image-prompt-cli/releases)
[![License](https://img.shields.io/badge/license-MIT-22c55e?style=flat-square)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.11%2B-6366f1?style=flat-square)](pyproject.toml)
[![Platform](https://img.shields.io/badge/platform-macOS%20%7C%20Linux%20%7C%20Windows-6366f1?style=flat-square)](pyproject.toml)
[![Deps](https://img.shields.io/badge/runtime_deps-4-6366f1?style=flat-square)](pyproject.toml)
[![Stars](https://img.shields.io/github/stars/SoftMeng/image-prompt-cli?style=social)](https://github.com/SoftMeng/image-prompt-cli)
[![Issues](https://img.shields.io/github/issues/SoftMeng/image-prompt-cli?style=flat-square)](https://github.com/SoftMeng/image-prompt-cli/issues)

<img src="./docs/screenshots/preview.svg" alt="image-prompt-cli 终端执行预览" width="860">

<br>

`方法论来自 Claude Code skill · 执行交给 CLI · 端点可换`

</div>

---

## 简介

`image-prompt-cli` 把一套成熟的文生图提示词 CoT 方法论（模式路由 → 5 段视觉要素 → 最终提示词 → 质量门控）固化成一条命令。

它不负责出图，只负责把**你的诉求**翻译成**画面长什么样**——写实物、写光线落点、写色彩关系，不写摄影技法参数，不写摄影家人名，不写抽象气质词。

```bash
image-prompt --workspace ./out \
  --input "雨天的城市街头，一位穿米色风衣的女孩撑着黑伞" \
  --idea "清冷孤独的调子"
```

```markdown
# 雨街独行者

## 一、思考过程
以空旷街面、持续细雨和冷灰蓝主调建立清冷感。…

## 二、视觉要素清单
### 1. 人物    ### 2. 服装    ### 3. 环境    ### 4. 构图镜头    ### 5. 氛围质感

## 三、最终完整提示词
阴雨午后的城市商业街，一名二十岁左右的东亚女孩独自走在湿亮的人行道上…
```

---

## 目录

- [✨ 核心亮点](#features)
- [🖼️ 效果展示](#gallery)
- [📋 前置依赖](#requirements)
- [🚀 快速上手](#quick-start)
- [⚙️ 配置说明](#configuration)
- [🧩 架构简述](#architecture)
- [🧪 开发与调试](#development)
- [📌 常见问题](#faq)
- [🤝 贡献指南](#contributing)
- [📄 License](#license)

---

<a id="features"></a>

## ✨ 核心亮点 Features

| | 能力 | 说明 |
|---|---|---|
| 🎯 | **方法论可迁移** | 提示词包由 skill 单向同步生成，改方法论改 skill，CLI 侧只做适配 |
| 🧭 | **6 模式自动路由** | `multi-shot` `few-shot` `xiezhen` `rag` `self-consistency` `default` 关键词命中即走 |
| 🎛 | **思考深度可调** | `reasoning_effort` 五档（low→max），直接决定成本与时延 |
| 🖼 | **不限人像题材** | 5 段固定、**段落名按主体类型自适应**：风景是"场景层次"，静物是"主体" |
| 🛡 | **输出质量门控** | 黑名单词、摄影技法词、抽象气质词、长度、硬换行、题材维度匹配逐项检查 |
| 🖼️ | **多模态参考图** | 最多 6 张本地图片随请求送入，模型自行判定每张图承担的作用 |
| 🧪 | **自带评估与验收资产** | 40 例质量评估 + 43 例 e2e 验收矩阵，产物随仓库提供 |

---

<a id="gallery"></a>

## 🖼️ 效果展示 Demo Gallery

<table>
<tr>
<td align="center"><img src="./docs/screenshots/gallery-portrait.svg" alt="人像题材产出示例" width="380"><br><sub>人像 · 5 段维度：人物/服装/环境/构图镜头/氛围质感</sub></td>
<td align="center"><img src="./docs/screenshots/gallery-still.svg" alt="静物题材产出示例" width="380"><br><sub>静物 · 主体维度改名为「橘猫」</sub></td>
<td align="center"><img src="./docs/screenshots/gallery-scene.svg" alt="场景题材产出示例" width="380"><br><sub>场景 · 场景层次/光线与时间/画面元素</sub></td>
</tr>
</table>

> [!TIP]
> 上图为占位图（由 `tools/placeholder_art.py` 生成）。真实截图放到 `docs/screenshots/` 替换同名文件即可；终端预览图建议用真实运行录屏替代。

<details>
<summary><b>真实产出片段 · 非人像题材（橘猫）</b></summary>

```markdown
### 1. 橘猫
一只体型圆润的橘猫趴在窗台上打盹，身体蜷成松散的一团，前爪垫在下巴下方，
后腿收在腹部一侧，长尾巴沿窗台边缘自然垂下。橘色皮毛分布着深浅相间的条纹，
头顶和背部颜色较深，腹部、胸口与爪尖偏奶白色；双眼闭合，耳朵放松地微微外撇。

### 2. 材质与细节
橘猫的短毛蓬松细密，侧光下可见背部毛发清晰的条纹与柔软轮廓，耳内露出浅色绒毛…
```

</details>

<details>
<summary><b>工作空间产物结构</b></summary>

```text
out/
├── 20261207143022-雨街独行者.md          # 交付物
└── runs/20261207143022-default/          # 中间产物
    ├── request.json      归一化后的请求（含 reasoning_effort）
    ├── mode.json         命中模式、命中依据、参考样本
    ├── prompt.md         实际发给模型的完整提示词
    ├── response_raw.txt  模型原始响应
    ├── samples/          本次参考样本
    └── checks.json       质量门控逐项结果
```

</details>

---

<a id="requirements"></a>

## 📋 前置依赖 Requirements

| 项 | 要求 |
|---|---|
| Python | ≥ 3.11 |
| 运行时依赖 | 仅 4 个：`typer` `rich` `httpx` `pydantic` |
| 模型端点 | 任意 OpenAI 兼容 Chat Completions 端点（实测 MiniMax-M4 / M3） |
| 网络 | 需要能访问该端点 |

> [!NOTE]
> 端点只要兼容 `/v1/chat/completions` 即可。请求体里的 `reasoning_effort`、`reasoning_split` 在不支持时会被自动降级去掉，并在终端提示，不会中断运行。

---

<a id="quick-start"></a>

## 🚀 快速上手 Quick Start

### 1️⃣ 安装

```bash
pip install image-prompt-cli
```

<details>
<summary><b>从源码运行</b></summary>

```bash
git clone https://github.com/SoftMeng/image-prompt-cli.git
cd image-prompt-cli
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
```

</details>

### 2️⃣ 配置端点

在 **CLI 同目录**放一个 `.env`（`pip install` 后即 `bin/` 目录）：

```bash
# .env
MY_OPENAI_PROXY_URL=https://api.minimaxi.com/v1
MY_OPENAI_API_KEY=sk-xxxxxxxx
MY_OPENAI_MODEL_NAME=MiniMax-M4
```

也可用环境变量直接给：

```bash
export MY_OPENAI_PROXY_URL=https://api.minimaxi.com/v1
export MY_OPENAI_API_KEY=sk-xxxxxxxx
export MY_OPENAI_MODEL_NAME=MiniMax-M4
```

### 3️⃣ 生成

```bash
image-prompt --workspace ./out --input "一碗热气腾腾的拉面，筷子架在碗沿"
```

看到 `交付物 ./out/2026…-热气腾腾的拉面.md` 即成功。

```bash
# 不想消耗额度？先看它准备怎么写
image-prompt --workspace ./out --input "…" --dry-run
```

---

<a id="configuration"></a>

## ⚙️ 配置说明 Configuration

### 环境变量

| 变量 | 必填 | 说明 |
|---|---|---|
| `MY_OPENAI_PROXY_URL` | ✅ | OpenAI 兼容端点，如 `https://api.minimaxi.com/v1` |
| `MY_OPENAI_API_KEY` | ✅ | 端点密钥 |
| `MY_OPENAI_MODEL_NAME` | ✅ | 模型名，如 `MiniMax-M4` |
| `MY_REASONING_EFFORT` | — | 思考深度 `low`/`medium`/`high`/`xhigh`/`max`，缺省 `low` |

> [!WARNING]
> 环境变量优先于 `.env`；`.env` 里的同名变量只在环境变量缺失时生效。`.env` 解析支持 `export` 前缀、引号包裹与行尾注释。

### 命令行参数

| 参数 | 必填 | 默认 | 说明 |
|---|---|---|---|
| `--workspace` | ✅ | — | 工作空间目录，交付物与中间产物都写在这里 |
| `--input` | ✅ | — | 用户原始诉求 |
| `--input-images` | — | — | 参考图路径，可重复传入，最多 6 张 |
| `--output-format` | — | `md` | `md`（5 段文档）/ `txt`（只有提示词）/ `json`（全量结构） |
| `--output-filename-format` | — | `${yyyyMMddHHmmss}-${desc}` | 交付物文件名模板 |
| `--idea` | — | — | 意图澄清，例如"让模型自由设计、增加多样性" |
| `--mode` | — | 自动路由 | 强制指定模式 |
| `--reasoning-effort` | — | `low` | 思考深度，直接决定成本与时延 |
| `--env-file` | — | — | 额外的 `.env` 路径 |
| `--seed` | — | — | 随机种子，复现抽样 |
| `--dry-run` | — | — | 只打印路由与提示词，不调用模型 |

文件名占位符：`${yyyyMMddHHmmss}` `${date}` `${time}` `${desc}` `${mode}` `${ext}`

### 模式

关键词命中即路由，优先级 `multi-shot > few-shot > xiezhen > rag > self-consistency > default`。

| 模式 | 触发词举例 | 行为 |
|---|---|---|
| `default` | 兜底 | 通用 5 段视觉要素 |
| `xiezhen` | 写真、摄影、人像、胶片、直闪 | 注入写真的成像机制与妆面/材质锚点 |
| `few-shot` | 按这个风格、照这个 | 拆解你给的样本再仿写 |
| `multi-shot` | 多样本、随机抽取 | 从 68 份样本库随机抽一份模仿 |
| `rag` | 找相似、库里找 | BM25 词法检索取相似样本后发散 |
| `self-consistency` | 多路径、不要保守、自由创作 | 三路径并行 + 评估矩阵选优 |

### 视觉要素：5 段固定，段名按题材走

不会给风景硬套"人物/服装"。

| 主体类型 | 5 段维度 |
|---|---|
| 人像 | 人物 / 服装 / 环境 / 构图镜头 / 氛围质感 |
| 静物 | 主体 / 材质与细节 / 环境 / 构图镜头 / 氛围质感 |
| 场景风景 | 场景层次 / 光线与时间 / 画面元素 / 构图镜头 / 氛围质感 |
| 建筑空间 | 空间结构 / 材料与肌理 / 光线与时间 / 构图镜头 / 氛围质感 |
| 图形抽象 | 形态与结构 / 色彩关系 / 材质质感 / 构图镜头 / 氛围质感 |

> [!TIP]
> 只有主体段允许换成具体主体名（静物的"主体"写成"橘猫"），其余段名保持稳定——文档才可比。

<details>
<summary><b>退出码</b></summary>

| 码 | 含义 |
|---|---|
| `0` | 成功 |
| `1` | 运行失败（调用失败、结构校验失败、门控 fail） |
| `2` | 参数或配置错误（含端点拒绝 `reasoning_effort` 取值） |
| `3` | 端点不可用（访问被拒、额度耗尽） |
| `4` | 请求超时 |

</details>

---

<a id="architecture"></a>

## 🧩 架构简述 Architecture

```mermaid
flowchart LR
    A[CLI 参数] --> B[模式路由]
    B --> C[提示词组装]
    C --> D[LLM 调用]
    D --> E[JSON 解析]
    E --> F[质量门控]
    F --> G[交付物]
```

- **提示词包是数据，不是代码** —— `base.md` + 主体维度表 + 6 个模式包，从 skill 单向同步
- **裸 httpx，不依赖 langchain** —— 端点差异由降级链吸收，不引入框架兜底
- **门控分两级** —— 结构性失败阻断交付，风格类问题只告警（超长只提醒、不重写）
- **方法论唯一事实源是 skill** —— CLI 侧只做适配改写，规则集中在同步脚本里

---

<a id="development"></a>

## 🧪 开发与调试 Development

```bash
.venv/bin/python -m pytest -q                    # 136 项离线测试，不打网络
.venv/bin/python tools/sync_prompts.py           # 从 skill 同步提示词包
.venv/bin/python tools/package.py                # 打 PyInstaller 单目录 + zip
MY_OPENAI_MODEL_NAME=MiniMax-M4 .venv/bin/python evals/run.py --batch batch1
```

### 评估资产与验收套件

`tests/` 管**功能正确性**（离线），`evals/` 管**研究型质量评估**，`e2e_tests/` 管**交付验收**。

**评估**：40 个用例覆盖 6 类主体 × 3 模式 × 3 档 effort，真实端点跑批后由 AI 按五个维度打分（意图还原 / 审美决断 / 转译保真 / 可出图性 / 规矩克制），每项附原文证据。

最近一批（20261207 batch2，40 例）：**40/40 成功 · 总分均值 23.35/25 · 基准线 95%**；修复验证批 batch3 把段名标签泄漏从 4/40 降到 0/40。报告见 [`evals/reports/`](evals/reports/)。

**验收**：43 个样本矩阵（6 模式 / 3 输出格式 / 5 档 effort / 多模态 / 边界输入 / 长规格转译 / 冲突拼接 / 双主体 / 英文室内 / 霓虹夜景 / 户外道具 / 侧脸逆光 / 关键词流 / 户外垂钓 / 精简输入对照 / 散文诗输入 / 跨媒介拼接 / 极短诉求）逐条断言 12 项——退出码、交付物、md 骨架、5 段要素、长度上限、段名标签泄漏、黑名单词、单段连续、json 结构、txt 一致性、参考图生效、门控无 fail。产物在 `e2e_workspace/`，随仓库入库作为验收证据。

```bash
MY_OPENAI_MODEL_NAME=MiniMax-M4 .venv/bin/python e2e_tests/run_e2e.py
```

> [!CAUTION]
> 评估结论只有达到既定门槛（同一维度低分比例 ≥40% / 同类越界比例 ≥30% / 维度切分不成立）才允许改提示词包 —— 不为提高分数调参。

### 契约文档

| 文档 | 内容 |
|---|---|
| [`docs/constraint/cli-contract.md`](docs/constraint/cli-contract.md) | 参数、默认值、产物布局、退出码 |
| [`docs/constraint/llm-contract.md`](docs/constraint/llm-contract.md) | 端点调用与降级链 |
| [`docs/constraint/prompt-pack.md`](docs/constraint/prompt-pack.md) | 提示词包来源、模式路由决策、维度表 |

---

<a id="faq"></a>

## 📌 常见问题 FAQ

<details>
<summary><b>提示词为什么会写"某人的侧脸"这种抽象词？</b></summary>

不会。基础包把抽象气质词列入黑名单，并给出翻译对照表（如 `boyfriend 风` → `明显大两号的宽松白衬衣、前襟解开三粒扣`）。门控还会二次扫描，命中即告警。
</details>

<details>
<summary><b>为什么提示词里没有"腮红""面中带桃粉"这类词？</b></summary>

这组词在中文文生图模型的语义场里高度共现，会触发模型在颧骨或鼻梁上方画出两块橘红色圆形色块。气色靠底妆本身的暖度做，不靠额外写脸颊颜色。
</details>

<details>
<summary><b>`reasoning_effort` 该选哪一档？</b></summary>

缺省 `low`。实测同一题目：`low` 约 14 秒 / 450 字符，`max` 约 44 秒 / 610 字符。先用 `low` 跑通，需要更细的推理时再抬档位。
</details>

<details>
<summary><b>输出会不会被人像模板套住？</b></summary>

不会。5 段数量固定，但段落名由模型按主体类型选取，并且只有主体段允许换成具体主体名。门控还有一条"维度与题材匹配"检查：诉求里没人却出现"人物"维度会告警。
</details>

<details>
<summary><b>英文诉求会产出英文提示词吗？</b></summary>

会。输出语种跟随输入语种：中文诉求 → 中文提示词，英文诉求 → 英文提示词，思考过程、5 个视觉要素的段名与内容、最终提示词统一语种。存在参考样本时跟随样本语种。交付物 md 的三个二级标题固定为中文——那是文档骨架，不是产出内容。
</details>

<details>
<summary><b>端点返回 400 说不支持某个参数怎么办？</b></summary>

`reasoning_effort`、`reasoning_split`、`response_format`、`temperature`、`max_tokens` 都支持自动降级：去掉该字段重试，并在终端提示"端点不支持这些请求字段，已降级"。但若端点是**拒绝取值**（如 `invalid reasoning_effort`），会直接报错退出，不会静默丢掉你的设置。
</details>

<details>
<summary><b>可以不带 Python 用吗？</b></summary>

可以。`tools/package.py` 产出单目录可执行程序与 zip，解压后把 `.env` 放在 `image-prompt` 同目录即可运行。
</details>

---

<a id="contributing"></a>

## 🤝 贡献指南 Contributing

欢迎提交 Issue 与 PR。

- **改提示词** → 改 skill `image-cot-gen`，然后跑 `tools/sync_prompts.py`；不要直接手改 `src/image_prompt_cli/prompts/`
- **跑评估** → `evals/run.py`，单例失败不中断整批；新增用例请在 `cases.json` 写明 `focus`（这个用例想暴露什么方法缺陷）
- **提 PR 前** → `pytest -q` 必须全绿；涉及提示词包的改动请附评估批次前后对比

---

<a id="license"></a>

## 📄 License

[MIT](LICENSE) © image-prompt-cli contributors
