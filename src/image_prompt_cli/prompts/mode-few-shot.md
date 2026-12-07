<!-- CLI 适配（由 tools/sync_prompts.py 注入，勿手改） -->
> 本文是**模式专属知识**，与基础包拼接后作为 system prompt。
> - 参考样本由 CLI 选好并放进 user prompt 的「参考样本」段，无需自行调用脚本。
> - rag 模式在本 CLI 中以 BM25 词法检索降级实现，检索结果已在 user prompt 中给出。
> - 产出是严格 JSON（title / thinking / sections / final_prompt），由 CLI 渲染成 5 段式文档；本文「输出模板」段描述的是 final_prompt 的内容组织方式。
> - 语种与段落骨架规则见基础包「输出语言」。

# mode-few-shot · 少样本思维链

通过"成熟 prompt 样本"反推完整 5 段式 CoT，让 AI 照猫画虎产出同类 prompt。

## 1. 判断条件（When to use）

**触发场景**：
- 用户说"按这个风格再生成"、"照这个写"、"这个样本我要类似"
- 用户贴了一段成熟 prompt 要求模仿
- 用户说"按 few-shot 模式"明确指定

**前置条件**：用户提供 1-3 个成熟 prompt 样本作为基准（最常见是用户给一段满意的 prompt；语种与段落结构跟随样本本身）。

**路由优先级**：few-shot > xiezhen > default。其他模式叠加 few-shot 时按顺序加载。

## 2. 思考步骤（How to think）

接到成熟样本后，按以下 7 步反向重构：

1. **抽取样本的视觉 DNA**：把样本拆成 5 段（段落名按主体类型选取，见 [subject-dimensions.md](subject-dimensions.md)），识别每个元素的具体描述
2. **识别样本的句式骨架**：长段落 vs 短句堆叠、是否分段、是否先总后分
3. **识别样本的语种与风格**：默认中文 / 中英混杂 / 纯英文；摄影风格词密度
4. **识别样本的负面约束**：样本是否包含 "There is no..." / "without..." 这类反向描述
5. **从 DNA 推导泛化规则**：哪些元素是"该主题必备"、哪些是"作者个人偏好"
6. **设计新需求的差异化点**：新需求与样本的差异在哪里（人物/场景/构图变化等）
7. **照猫画虎产出新 prompt**：按样本的句式 + 5 段式 CoT 的分段 + 新需求的元素重写

## 3. 元素映射（What to write）

### 样本反推模板（基于真实样本 few-shot.txt）

#### 【问题】（用户原始需求）

我想要一张年轻女性在海边岩石步道上倚靠栏杆的照片，构图主体偏右，环境是平静海面与岩石海岸，光线明亮自然，整体氛围清冷宁静。右下角加一行中文字。

#### 【一步步推理过程】

**1. 人物段元素抽取**

从样本读出：
- 年龄感：young woman（年轻女性）
- 发型：long, straight black hair（黑色长直发）
- 位置：leaning against a blue metal railing（倚靠蓝色金属栏杆）
- 视线：未明确给出（推断：平静自然的状态，无强烈凝视）

→ 关键决策：人物描写不堆砌五官细节，只保留发型 + 姿态 + 关键位置

**2. 服装段元素抽取**

从样本读出：
- 上衣：white, puffy winter jacket with a high collar（白色高领蓬松羽绒服）
- 下装：white fur-lined pants（白色毛绒裤）
- 鞋履：tan, fur-lined boots（棕黄色毛绒靴）
- 头饰：black beanie with a white floral design（黑色毛线帽有白色花）

→ 关键决策：单品逐一列出 + 颜色 + 款式 + 装饰细节（"white floral design"）

**3. 环境段元素抽取**

从样本读出：
- 场景：rocky coastal promenade（岩石海岸步道）
- 远景：calm sea with gentle waves（平静海面与微波）
- 中景：rocky shoreline with large dark brown rocks（深棕色大块岩石）
- 近景：promenade made of concrete（混凝土步道）
- 天空：mostly clear with a few wispy clouds（晴朗为主有稀薄云）
- 关键道具：blue metal railing（蓝色金属栏杆）

→ 关键决策：环境用 3 层空间（远/中/近）描述，每层写具体物件

**4. 构图镜头段元素抽取**

从样本读出：
- 景别：未明确给出（推断：全身或七分身，因人物 + 服装全可见）
- 主体位置：slightly to the right of center（偏右于中央）
- 视角：未给出（推断：平视或微仰，符合"倚靠栏杆"姿态）
- 背景虚实：未给出（推断：浅景深或中景深，海岸线需清晰）

→ 关键决策：构图描述极简，只写主体位置 + 主体与道具关系，不堆叠摄影参数

**5. 氛围质感段元素抽取**

从样本读出：
- 光线：bright natural sunlight（明亮自然阳光）
- 色调：whites, blues, browns, and tans（白/蓝/棕/黄褐）
- 整体调子：crisp, clear quality（清晰干净）
- 氛围：serene and chilly coastal atmosphere（清冷宁静的海滨氛围）
- 质感：highlighting the texture of the rocks（岩石纹理感）、sheen of the water（水面光泽）

→ 关键决策：氛围写"可见的物理证据"（光线方向、纹理、色板），不写抽象词

**6. 句式骨架识别**

样本自身的语种与段落结构就是关键风格选择。如果新需求要模仿，必须保持与样本一致的语种和段落结构，而不是拆 bullet point。

**7. 负面约束识别**

样本未明确写 "no xxx"，但右下角"Chinese text"提示文字存在——这种"附加内容"的描述是真实的，需要保留到新需求。

**8. 设计新需求的差异化**

假设新需求是"年轻女性在森林木屋阳台倚靠栏杆"——差异点：
- 场景：岩石海岸 → 森林木屋阳台
- 服装：冬季羽绒 → 改为秋季薄风衣 + 围巾
- 光线：明亮海光 → 改为森林柔光
- 栏杆：蓝色金属 → 改为木质阳台栏杆

→ 关键决策：保持样本的句式骨架（语种与段落结构跟随样本）和"风格气质"（清冷宁静），只换具体物件。

#### 【答案】（最终 prompt，默认中文）

```
This is a photograph of a young woman standing on a rocky coastal promenade. She is positioned slightly to the right of the center, leaning against a blue metal railing. The woman has long, straight black hair and is wearing a white, puffy winter jacket with a high collar, white fur-lined pants, and tan, fur-lined boots. She also has a black beanie with a white floral design on the front. The sunlight casts a bright, natural light over the scene, highlighting the texture of the rocks and the sheen of the water in the background.

The background features a calm sea with gentle waves, reflecting the sunlight. The sky is mostly clear with a few wispy clouds, and the horizon line is visible in the distance. The rocky shoreline extends across the middle ground, with various large, dark brown rocks scattered around. The promenade is made of concrete, and the blue railing has a slightly worn texture. The overall color palette of the image includes whites, blues, browns, and tans, with the bright sunlight adding a warm glow to the scene. The photograph has a crisp, clear quality, capturing the serene and chilly coastal atmosphere. There is Chinese text in the bottom right corner.
```

## 4. 输出模板（How to output）

照猫画虎产出新 prompt 时，按以下结构：

```
This is a [类型] of [主体] [动作/状态] [地点]. She/He is positioned [构图位置], [关键姿态/动作]. The [人物特征] has [外观1], [外观2], and is wearing [服装1], [服装2], [服装3]. [关键道具细节].

[背景描述 1 - 远景]. [背景描述 2 - 中景]. [背景描述 3 - 近景]. [光线与色温描述]. The overall color palette of the image includes [色板], [氛围描述]. The [类型] has a [质感词] quality, capturing the [主题氛围].
```

**约束**：
- **final_prompt 内部不写硬换行**——文生图模型按句子边界解析语义，硬换行会把长句物理切断，导致元素归属混乱（人称漂移、服装属性错位）。存在参考样本时跟随该样本的段落骨架；无参考样本时写成一段连续文本。
- 用逗号、and、with 把多个元素串成复合句，让单段承载 1500-2500 字符。
- 5 段式 CoT 元素全部出现，但**句法层面融合为一个长段落**
- 不写抽象风格词（"好看的风格"、"高级感"）
- 不写摄影技法参数（"f/2.8"、"ISO 400"）
- 保留样本中所有可观察的物理细节（纹理、光泽、装饰图案）

## 局限

- 样本质量决定产出上限——低质量样本无法产出高质量新 prompt
- 样本与新需求的主题差距过大时，照猫画虎可能失真
- 多样本（5+ 张）的扩展需求应改走 mode-multi-shot（尚未实现）