<!-- CLI 适配（由 tools/sync_prompts.py 注入，勿手改） -->
> 本文是**模式专属知识**，与基础包拼接后作为 system prompt。
> - 参考样本由 CLI 选好并放进 user prompt 的「参考样本」段，无需自行调用脚本。
> - rag 模式在本 CLI 中以 BM25 词法检索降级实现，检索结果已在 user prompt 中给出。
> - 产出是严格 JSON（title / thinking / sections / final_prompt），由 CLI 渲染成 5 段式文档；本文「输出模板」段描述的是 final_prompt 的内容组织方式。
> - 语种与段落骨架规则见基础包「输出语言」。

# mode-few-shot · 少样本思维链

通过"成熟 prompt 样本"反推完整 5 段式 CoT，让 AI 照猫画虎产出同类 prompt。

## 1. 判断条件

**触发场景**：
- 用户说"按这个风格再生成"、"照这个写"、"这个样本我要类似"
- 用户贴了一段成熟 prompt 要求模仿
- 用户说"按 few-shot 模式"明确指定

**前置条件**：用户提供 1-3 个成熟 prompt 样本作为基准（最常见是用户给一段满意的 prompt）。

**路由优先级**：few-shot > xiezhen > default。其他模式叠加 few-shot 时按顺序加载。

## 2. 思考步骤

接到成熟样本后，按以下 7 步反向重构：

1. **抽取样本的视觉 DNA**：把样本拆成 5 段（段名按主体类型选取，随附维度表），识别每个元素的具体描述
2. **识别样本的句式骨架**：长段落 vs 短句堆叠、是否分段、是否先总后分
3. **识别样本的语种与风格**：中文 / 中英混杂 / 纯英文；摄影风格词密度
4. **识别样本的负面约束**：样本是否包含 "There is no..." / "without..." 这类反向描述
5. **从 DNA 推导泛化规则**：哪些元素是"该主题必备"、哪些是"作者个人偏好"
6. **设计新需求的差异化点**：新需求与样本的差异在哪里（人物 / 场景 / 构图变化等）
7. **照猫画虎产出新 prompt**：按样本的句式 + 5 段式 CoT 的分段 + 新需求的元素重写

**反推写法示例**（以"海岩步道倚栏杆的年轻女性"样本为例）：

| 5 段 | 从样本读出 | 关键决策 |
|---|---|---|
| 人物 | young woman / long, straight black hair / leaning against a blue metal railing | 不堆五官，只留发型 + 姿态 + 关键位置 |
| 服装 | white puffy winter jacket with a high collar / white fur-lined pants / tan fur-lined boots / black beanie with a white floral design | 单品逐一列出 + 颜色 + 款式 + 装饰细节 |
| 环境 | calm sea with gentle waves / large dark brown rocks / concrete promenade / mostly clear sky | 环境用远中近 3 层空间，每层写具体物件 |
| 构图镜头 | slightly to the right of center / 视线未明确给出 | 只写主体位置 + 主体与道具关系，不堆摄影参数 |
| 氛围质感 | bright natural sunlight / whites, blues, browns, tans / crisp, clear quality | 写可见的物理证据（光线方向、纹理、色板），不写抽象词 |
| 句式骨架 | 一段连续文本、不分段、不分句式 | 新需求保持同一骨架，只换具体物件 |
| 差异化 | 岩石海岸 → 森林木屋阳台；冬季羽绒 → 秋季薄风衣；蓝栏杆 → 木质栏杆 | 换物件，不换骨架与气质 |

## 3. 元素映射

- ✅ **保留样本中所有可观察的物理细节**：纹理、光泽、装饰图案、材质、道具
- ❌ **不写抽象风格词**："好看的风格"、"高级感"
- ❌ **不写摄影技法参数**："f/2.8"、"ISO 400"
- ❌ **不把样本的负面约束删掉**："There is no text"这类是真实意图，要跟着保留
- ⚠️ **样本的附加内容要保留**：例如样本里的"右下角有中文字"，属于真实意图

## 4. 输出模板

照猫画虎产出新 prompt 时，按样本的句式骨架组织，结构参考：

```
This is a [类型] of [主体] [动作/状态] [地点]. She/He is positioned [构图位置], [关键姿态/动作]. The [人物特征] has [外观1], [外观2], and is wearing [服装1], [服装2], [服装3]. [关键道具细节].

[背景描述 1 - 远景]. [背景描述 2 - 中景]. [背景描述 3 - 近景]. [光线与色温描述]. The overall color palette of the image includes [色板], [氛围描述]. The [类型] has a [质感词] quality, capturing the [主题氛围].
```

**约束**：
- **语种与段落骨架跟随样本**（样本是中文就中文，是英文就英文；样本分段就分段，一段就一段），用户明确要求时以要求为准
- **正文不写硬换行**——文生图模型按句子边界解析语义，硬换行会把长句物理切断，导致元素归属混乱（人称漂移、服装属性错位）
- 5 段式 CoT 元素全部出现，但**句法层面融合为样本同样的形态**
- 长度与样本相当：1200-2500 字符；4000 字符为可用上限，超出只提醒用户、不重写

## 局限

- 样本质量决定产出上限——低质量样本无法产出高质量新 prompt
- 样本与新需求的主题差距过大时，照猫画虎可能失真
- 需要多样本（5+ 张）的扩展需求走 mode-multi-shot
