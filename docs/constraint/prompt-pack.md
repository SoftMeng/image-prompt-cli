# 提示词包契约

## 来源与同步

- 唯一事实源：skill `image-cot-gen`（`~/.claude/skills/image-cot-gen`）
- 派生产物：`src/image_prompt_cli/prompts/mode-*.md`（6 个模式）、`src/image_prompt_cli/prompts/subject-dimensions.md`（维度对照表）、`src/image_prompt_cli/examples/library/*.txt`（68 份样本）
- 同步：`python3 tools/sync_prompts.py`，单向，附 CLI 适配改写
- `src/image_prompt_cli/prompts/base.md` 是本项目新增的基础包（铁律、黑名单、JSON 契约、自检），不来自 skill

system prompt 的拼装顺序：`base.md` → `subject-dimensions.md` → 模式文件（`pipeline/assemble.py`）。

## 主体类型与视觉要素维度

维度对照表的唯一出处是 skill 的 `references/subject-dimensions.md`（2026-12-07 新增）：

| 主体类型 | 5 段维度 |
|---|---|
| 人像 | 人物 / 服装 / 环境 / 构图镜头 / 氛围质感 |
| 静物 | 主体 / 材质与细节 / 环境 / 构图镜头 / 氛围质感 |
| 场景风景 | 场景层次 / 光线与时间 / 画面元素 / 构图镜头 / 氛围质感 |
| 建筑空间 | 空间结构 / 材料与肌理 / 光线与时间 / 构图镜头 / 氛围质感 |
| 图形抽象 | 形态与结构 / 色彩关系 / 材质质感 / 构图镜头 / 氛围质感 |

规则：5 段不可增删、顺序稳定；**只有主体段允许换成具体主体名**（"主体"→"橘猫"），其余段名保持原名；诉求没有人物时不凭空加人。

契约侧对应（`models.py`）：`sections` 恒 5 项，段落名不做白名单校验，只约束数量、名称唯一、内容非空；5 个标准名齐备时按标准顺序重排，否则保持模型顺序。别名归一只覆盖中文同义词（角色→人物、服饰→服装等），英文段名原样保留——输出语种跟随输入语种时不得改写为中文。

## 适配改写

模式文件已改成**环境中立**（不含 CLI 不存在的动作、不含跨文档指代），同步脚本只做两件事：

| 环节 | 处理 | 原因 |
|---|---|---|
| 注入适配说明头 | 见脚本 `ADAPTATION_HEADER` | 说明样本检索与 JSON 产出由 CLI 负责 |
| self-consistency 产出形态 | 源文件"文档形态/单一结构化文档形态"两行 → "只交付优选的那一份，评估写进 thinking" | 手动场景展示三候选，CLI 场景只交付赢家 |

2026-12-09 之前的 `REWRITES`（黑名单指代、语种、"一段连续中文"等 12 条）已随源头修正全部删除——打补丁不是修复方式。

## 模式路由

优先级 `multi-shot > few-shot > xiezhen > rag > self-consistency > default`。

2026-12-09 起 skill 内部口径已统一：`modes-index.md` 与各模式文件的"路由优先级"行都以此为准（此前 `mode-self-consistency.md` 与 `mode-rag.md` 各自写了一套顺序）。CLI 侧 `modes/registry.py` 的 `PRIORITY` 与之一致。

## 关键词表与源文件的偏离

`modes/registry.py` 的关键词取自各模式文件的"触发关键词"，但删掉了 `风格`、`成像` 这类过于宽泛的词——CLI 按关键词自动路由，不像 skill 那样由人阅读判断，宽泛词会让绝大多数输入误命中写真模式。

| 模式 | 关键词 |
|---|---|
| multi-shot | multi-shot、多样本、随机抽取、抽取一个样本、给我一个样本、从库里抽、random sample、pick one、sample pool |
| few-shot | few-shot、按这个风格、照这个、这个样本、参考这段提示词、模仿这段 |
| xiezhen | 写真、摄影、人像、时装、街拍、棚拍、妆面、胶片、直闪、柔雾、bloom、富士、尼康、canon、portrait、photography、film、vintage、cinematic、editorial、fashion、lookbook、campaign |
| rag | rag、向量检索、找相似、相似样本、库里找、检索样本 |
| self-consistency | self-consistency、自洽、多路径、三角心智、多个候选、3 个候选、选出最出彩、拒绝保守、多方案对比、自由创作、发散、多样性、不要保守 |

`自由模式`/`随机模式`/`free mode` 走随机分支，从 6 个模式中随机选一个（`--seed` 可复现）。

## rag 模式降级

skill 的 rag 模式依赖 Chroma 向量库 + Granite INT8 ONNX 模型（合计约 118MB），不适合随 CLI 分发。本项目降级为 **BM25 词法检索**：

- 对 68 份样本做 BM25（k1=1.5, b=0.75），取 top-3 作为参考样本
- 分词：中文按单字 + 二元组，英文按小写词
- 零第三方依赖

**已知限制**：样本库是英文，中文诉求检索不到相似样本，此时退回随机抽样 3 份（`--seed` 可复现）。`mode.json` 里 `retrieval` 字段恒为 `lexical-bm25`，用于说明降级事实。

## 语种与段落骨架

规则统一为：**有参考样本 → 跟随参考样本的语种与段落骨架；无参考样本 → 跟随输入语种，写成一段连续文本**。基础包「输出语言」是这条规则的唯一出处。

输出语种由输入决定：输入以中文为主 → 中文，以英文为主 → 英文，混排按占比更多的语言；用户明确要求时以要求为准。该规则由用户于 2026-12-08 拍板（此前为"默认中文"，实测同一英文输入两次跑分别产出英文与中文，语种不稳定）。

落地方式：`pipeline/language.py` 按字符占比判定输入语种，`assemble.py` 把语种指令追加在 system prompt 末尾（指令正文用目标语言本身书写，权重高于包内的通用表述），英文运行时同时给出 5 个英文段名。

## 质量门控与源规则的关系

`pipeline/checks.py` 把 image-cot-gen 的反向自检落成代码：

| 检查 | 级别 | 源规则 |
|---|---|---|
| 最终提示词非空 | fail | 提示词必须可独立复制使用 |
| 视觉要素完整（5 段、名称不重复、无空段） | fail | 5 段可加不可减 |
| 长度 ≤ 4000 | warn | 超过 4000 字符请提醒用户，无需重写 |
| 腮红/面中黑名单 | warn | 提示词黑名单 |
| 摄影技法词 / 摄影家人名 / 抽象气质词 | warn | 写作铁律 |
| 单段连续（无参考样本时） | warn | 正文不写硬换行 |
| 占位符已替换 | warn | 签名约束：默认不写署名 |
| 维度与题材匹配 | warn | 诉求无人像意图却出现人物维度 → 提示硬套人像模板 |

## skill 变更记录

| 日期 | 变更 | 影响 |
|---|---|---|
| 2026-12-07 | 新增 `references/subject-dimensions.md`（主体类型 → 维度对照表）；`template.md` / `mode-default.md` / `mode-few-shot.md` / `mode-multi-shot.md` / `mode-rag.md` / `cot-pattern.md` / `SKILL.md` 里的固定"人物→服装→环境→构图镜头→氛围质感"表述改为引用该表 | 人像路径行为不变；非人像题材不再被硬套人像模板 |
| 2026-12-09 | skill 提示词包全量审查与优化：删 CLI 环境不存在的动作（`extract_sample.py` / `rag_retrieve.py` 调用）；拆出 `references/rag-implementation.md`（模式文件只留方法论）；统一语种口径为跟随输入、路由优先级为 modes-index 口径；xiezhen「道具元素必须追加括号说明」改为"只写实际出现的道具"；xiezhen 人物/服装段不再覆盖用户诉求；multi-shot 长度规则由"样本×1.2 倍"改为"不补充样本外的信息类型 + 与样本相当"；few-shot 长示例压缩为要点表；self-consistency 产出形态分"文档 / 单一结构化文档"两种；`sync_prompts.py` 删除 12 条补丁 | 段落泄漏（e32 括号句）消失；e2e 定向复核 5 例全绿（e03/e04/e06/e32/e34）；未重跑的 32 例产物仍是 2026-12-08 提示词包快照 |
