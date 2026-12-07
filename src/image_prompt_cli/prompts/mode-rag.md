<!-- CLI 适配（由 tools/sync_prompts.py 注入，勿手改） -->
> 本文是**模式专属知识**，与基础包拼接后作为 system prompt。
> - 参考样本由 CLI 选好并放进 user prompt 的「参考样本」段，无需自行调用脚本。
> - rag 模式在本 CLI 中以 BM25 词法检索降级实现，检索结果已在 user prompt 中给出。
> - 产出是严格 JSON（title / thinking / sections / final_prompt），由 CLI 渲染成 5 段式文档；本文「输出模板」段描述的是 final_prompt 的内容组织方式。
> - 语种与段落骨架规则见基础包「输出语言」。

# mode-rag · 检索增强模式（词法检索降级版）

从随包样本库检索最相似样本，作为 CoT 推理的上下文参考。

## 1. 判断条件（When to use）

**触发关键词**：
- 中文：rag / 向量检索 / 检索增强 / 库里找相似的 / 检索参考
- 英文：rag / vector retrieval / retrieval augmented / similar from library

**触发场景**：
- 用户希望"基于历史样本检索最相似的写"
- 用户没有具体样本但希望"按某种风格延伸"
- 用户的参考需求不明确（既不是 few-shot 也不是 multi-shot）

**路由优先级**：self-consistency > multi-shot > few-shot > xiezhen > **rag** > default

## 2. 思考步骤（How to think）

接到新需求后，按以下 6 步执行：

1. **意图解析**：用户输入 → 准备 query 字符串
2. **取用检索结果**：CLI 已用 BM25 词法检索从样本库取出最相似的若干样本，放在 user prompt 的「参考样本」段
3. **读样本**：
 - 每条样本是一份成熟 prompt，含完整正文
 - 逐条判断它承担的作用（风格参考 / 元素参考 / 结构参考）
4. **结果喂给 CoT**：
 - 样本作为「整体风格与具体写法的参考」（不直接复制，按需吸收）
 - 每条样本的强项作为意图锚点（场景/光线/服装/构图/情绪维度）
5. **5 段 CoT 输出**：按 default 模式的 5 段结构产出（段落名按主体类型选取，见 [subject-dimensions.md](subject-dimensions.md)），结合检索结果
6. **不做血缘标注**：样本来源由 CLI 记录在 mode.json，不要写进最终提示词

## 3. CLI 实现说明

CLI 以 BM25 词法检索从随包样本库取出最相似的样本，放在 user prompt 的「参考样本」段；不需要执行任何命令，也不要在产出里提及检索实现。

## 4. 与其它模式的差异

| 维度 | few-shot / multi-shot | rag |
|---|---|---|
| 样本选择 | 固定 / 随机 | Top-K 词法排序（BM25）|
| 检索成本 | 0 | 本地推理 < 100ms |
| 适用场景 | 已知风格 | 探索相似风格 |
| 过滤能力 | 无 | metadata 过滤（tag）|
| 准确率 | 依赖样本明确度 | 依赖 embedding 模型 + tag 字典 |