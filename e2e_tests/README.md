# e2e 验收测试

`image-prompt-cli` 的**验收回归套件**：43 个样本矩阵 → 逐条断言 → PASS/FAIL。产物落在 `e2e_workspace/`，作为交付验收证据入库。

与另外两套的分工：

| 套件 | 定位 | 判定 | 是否打真实端点 |
|---|---|---|---|
| `tests/` | 功能正确性 | pytest 离线断言 | 否 |
| `evals/` | 研究型质量评估 | AI 逐例五维打分 | 是（批次式） |
| `e2e_tests/` | **交付验收** | 脚本逐条断言 | 是（43 例矩阵） |

## 跑

```bash
# 需要模型配置（环境变量或 CLI 同目录的 .env）
MY_OPENAI_MODEL_NAME=MiniMax-M4 .venv/bin/python e2e_tests/run_e2e.py

# 只跑指定样本
.venv/bin/python e2e_tests/run_e2e.py --only e01-mode-default,e14-multimodal-one

# 保留中间产物（prompt.md / response_raw.txt），默认跑完即删
.venv/bin/python e2e_tests/run_e2e.py --keep
```

退出码：`0` 全部通过 ｜ `1` 有失败或端点不可用 ｜ `2` 参数/环境错误。

单例失败不中断整批；端点返回 3（额度耗尽/被拒）立即中止并标记剩余样本跳过——不空转额度。

## 样本矩阵（43 例）

| 覆盖轴 | 样本 |
|---|---|
| 6 个模式 | `e01` default、`e02` xiezhen、`e03` few-shot、`e04` multi-shot、`e05` rag、`e06` self-consistency |
| 3 种输出格式 | `e07` txt、`e08` json、其余 md |
| 5 档思考深度 | `e10` medium、`e11` high、`e12` xhigh、`e13` max、其余 low |
| 多模态 | `e14` 单参考图、`e15` 双参考图（`fixtures/*.png`） |
| 边界输入 | `e16` 零信息、`e17` 英文、`e18` 超长多约束、`e19` 特殊字符 |
| idea 通道 | `e20` 正向、`e21` 负向 |
| 题材广度 | `e22` 建筑 … `e30` 运动 |
| 其他 | `e09` 自定义文件名模板、`e31` 长规格转译（英文提示头 + 中文分段规格）、`e32` 多段拼接冲突规格、`e33` 双主体暗黑玄幻场景、`e34` 英文诉求 + 明亮室内、`e35` 霓虹夜景时装、`e36` 街头棒棒糖人像、`e37` 侧脸逆光特写、`e38` 关键词流式中文诉求、`e39` 户外溪流垂钓、`e40` 同题材精简输入对照、`e41` 散文诗式输入、`e42` 跨媒介跨题材拼接、`e43` 极短诉求 + 歧义词 |

矩阵定义在 `matrix.json`，字段：`input` / `idea` / `mode` / `reasoning_effort` / `output_format` / `output_filename_format` / `input_images` / `expect_ref_image` / `has_sample_context` / `focus`。

## 断言（12 条定义，每例按格式实际执行 10–11 条）

| # | 断言 |
|---|---|
| A1 | 退出码为 0 |
| A2 | 交付物存在且非空 |
| A3 | md 骨架完整（三个二级标题 + 5 个 `### N.` 小节 + ``` 围栏） |
| A4 | 五个视觉要素齐全、名称唯一、内容非空 |
| A5 | 最终提示词非空且 ≤4000 字符 |
| A6 | 无段名标签泄漏（`场景层次：` 这类结构标签） |
| A7 | 无黑名单词与摄影技法词 |
| A8 | 单段连续（存在参考样本时豁免） |
| A9 | json 交付物可解析且字段齐全、sections 为 5 项 |
| A10 | 交付物与原始响应一致；txt 内容等于最终提示词 |
| A11 | 多模态样本的思考过程说明了参考图作用 |
| A12 | 质量门控无 fail 级项 |

断言读取 `e2e_workspace/<id>/` 下的交付物与 `runs/*/response_raw.txt`，与 CLI 内部实现解耦——改 CLI 不会让断言跟着漂移。

## 产物

```
e2e_workspace/
  summary.json          43 例逐例结果 + 汇总统计
  <sample_id>/
    <交付物>.<ext>       md / txt / json
    result.json         该例 12 条断言明细
    checks.json         质量门控逐项
    runs/…              中间产物（默认跑完删除，--keep 保留）
```

`summary.json` 记录模型、端点、执行时间、通过/失败计数与每例断言明细，便于跨批次对比。
