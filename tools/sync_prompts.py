#!/usr/bin/env python3
"""从 image-cot-gen skill 同步提示词包与样本库，并做 CLI 适配改写。

用法：
    python3 tools/sync_prompts.py [--source ~/.claude/skills/image-cot-gen]

同步方向单向：skill 是唯一事实源，CLI 侧只做适配，不新增方法论。
"""

from __future__ import annotations

import argparse
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TARGET = ROOT / "src" / "image_prompt_cli"
DEFAULT_SOURCE = Path.home() / ".claude" / "skills" / "image-cot-gen"

MODES = ("default", "xiezhen", "few-shot", "multi-shot", "self-consistency", "rag")

ADAPTATION_HEADER = """<!-- CLI 适配（由 tools/sync_prompts.py 注入，勿手改） -->
> 本文是**模式专属知识**，与基础包拼接后作为 system prompt。
> - 参考样本由 CLI 选好并放进 user prompt 的「参考样本」段，无需自行调用脚本。
> - rag 模式在本 CLI 中以 BM25 词法检索降级实现，检索结果已在 user prompt 中给出。
> - 产出是严格 JSON（title / thinking / sections / final_prompt），由 CLI 渲染成 5 段式文档；本文「输出模板」段描述的是 final_prompt 的内容组织方式。
> - 语种与段落骨架规则见基础包「输出语言」。

"""

REWRITES: tuple[tuple[str, str], ...] = (
    (r"SKILL\.md 顶层[“\"]?提示词黑名单[”\"]?段[^\n]*", "黑名单见基础包「提示词黑名单」段"),
    (r"SKILL\.md 的反向自检", "基础包的反向自检"),
    (r"SKILL\.md 写作铁律", "基础包写作铁律"),
    (r"SKILL\.md 顶层默认中文", "基础包默认中文"),
    (
        r"语种按 基础包默认中文，用户明确要求英文时再切英文",
        "语种与段落结构跟随样本本身",
    ),
    (
        r"\*\*一段连续中文.*?不允许出现在正文里。",
        "**final_prompt 内部不写硬换行**——文生图模型按句子边界解析语义，"
        "硬换行会把长句物理切断，导致元素归属混乱（人称漂移、服装属性错位）。"
        "存在参考样本时跟随该样本的段落骨架；无参考样本时写成一段连续文本。",
    ),
    (
        r"- 一段连续中文[^\n]*",
        "- final_prompt 跟随参考样本的语种与段落骨架；无参考样本时写成一段连续文本",
    ),
    (
        r"保持样本的句式骨架（[“\"]?一段连续中文[^)）]*[)）]",
        "保持样本的句式骨架（语种与段落结构都跟随样本本身）",
    ),
    (
        r"样本是默认中文的一段连续描述，\*\*不分段、不分句式\*\*[^\n]*",
        "样本自身的语种与段落结构就是关键风格选择。如果新需求要模仿，"
        "必须保持与样本一致的语种和段落结构，而不是拆 bullet point。",
    ),
    (
        r"抽取的样本\*\*几乎都是[“\"]?一段连续中文[”\"]?\*\*[^\n]*",
        "抽取的样本各有自己的语种与段落骨架。新需求产出必须保持该骨架的结构特征"
        "（不堆摄影参数），语种跟随样本。",
    ),
    (
        r"保持样本的[“\"]句式骨架[”\"]（一段连续中文[^)）]*[)）]",
        "保持样本的句式骨架（语种与段落结构跟随样本）",
    ),
)

MODE_REWRITES: dict[str, tuple[tuple[str, str], ...]] = {
    "default": (
        (
            r"- \*\*语言\*\*：默认中文[^\n]*",
            "- **语言**：跟随输入语种（输入以中文为主 → 中文，以英文为主 → 英文）；"
            "用户明确要求时以要求为准",
        ),
    ),
    "multi-shot": (
        (
            r"1\. \*\*抽取样本\*\*：[^\n]*",
            "1. **取用样本**：CLI 已从样本库随机抽取 1 份样本，放在 user prompt 的「参考样本」段",
        ),
        (
            r"### 抽取脚本调用.*?固定随机种子（保证可复现）",
            "### 取用样本\n\n"
            "CLI 已把随机抽中的样本放进 user prompt 的「参考样本」段，直接取用；"
            "需要复现时用 `--seed` 指定种子。",
        ),
        (r"调用 extract_sample\.py 随机抽取", "CLI 随机抽取"),
    ),
    "rag": (
        (
            r"# mode-rag · 向量增强检索模式（Chroma 版）",
            "# mode-rag · 检索增强模式（词法检索降级版）",
        ),
        (
            r"从内置 Chroma 真向量库检索最相似样本，作为 CoT 推理的上下文参考。",
            "从随包样本库检索最相似样本，作为 CoT 推理的上下文参考。",
        ),
        (
            r"2\. \*\*调用检索脚本\*\*：[^\n]*",
            "2. **取用检索结果**：CLI 已用 BM25 词法检索从样本库取出最相似的若干样本，"
            "放在 user prompt 的「参考样本」段",
        ),
        (
            r"3\. \*\*解析结果\*\*：\n[^\n]*\n[^\n]*",
            "3. **读样本**：\n"
            " - 每条样本是一份成熟 prompt，含完整正文\n"
            " - 逐条判断它承担的作用（风格参考 / 元素参考 / 结构参考）",
        ),
        (
            r"- `?top_prompts`? 作为[^\n]*",
            "- 样本作为「整体风格与具体写法的参考」（不直接复制，按需吸收）",
        ),
        (
            r"- `?tags`? 作为意图锚点[^\n]*",
            "- 每条样本的强项作为意图锚点（场景/光线/服装/构图/情绪维度）",
        ),
        (
            r"6\. \*\*标注血缘\*\*：[^\n]*",
            "6. **不做血缘标注**：样本来源由 CLI 记录在 mode.json，不要写进最终提示词",
        ),
        (r"## 7\. 与其它模式的差异", "## 4. 与其它模式的差异"),
        (r"Top-K 语义排序（Chroma）", "Top-K 词法排序（BM25）"),
    ),
}

SECTION_TRIMS: dict[str, tuple[str, str, str]] = {
    "rag": (
        "## 3. 数据结构设计",
        "## 7.",
        "## 3. CLI 实现说明\n\n"
        "CLI 以 BM25 词法检索从随包样本库取出最相似的样本，放在 user prompt 的「参考样本」段；"
        "不需要执行任何命令，也不要在产出里提及检索实现。\n\n",
    ),
}


def apply_rewrites(text: str, rewrites: tuple[tuple[str, str], ...]) -> str:
    for pattern, replacement in rewrites:
        text = re.sub(pattern, replacement, text, flags=re.S)
    return text


def trim_section(text: str, start_marker: str, end_marker: str, replacement: str) -> str:
    start = text.find(start_marker)
    end = text.find(end_marker)
    if start < 0 or end < 0 or end <= start:
        return text
    return text[:start] + replacement + text[end:]


def adapt(text: str, mode: str) -> str:
    text = apply_rewrites(text, REWRITES)
    if mode in SECTION_TRIMS:
        start_marker, end_marker, replacement = SECTION_TRIMS[mode]
        text = trim_section(text, start_marker, end_marker, replacement)
    text = apply_rewrites(text, MODE_REWRITES.get(mode, ()))
    return ADAPTATION_HEADER + text


def sync(source: Path) -> None:
    prompts = TARGET / "prompts"
    library = TARGET / "examples" / "library"
    prompts.mkdir(parents=True, exist_ok=True)
    library.mkdir(parents=True, exist_ok=True)

    for mode in MODES:
        origin = source / "references" / f"mode-{mode}.md"
        target = prompts / f"mode-{mode}.md"
        target.write_text(adapt(origin.read_text(encoding="utf-8"), mode), encoding="utf-8")
        print(f"synced {target.relative_to(ROOT)}")

    dimensions = source / "references" / "subject-dimensions.md"
    shutil.copy2(dimensions, prompts / "subject-dimensions.md")
    print(f"synced {(prompts / 'subject-dimensions.md').relative_to(ROOT)}")

    for path in sorted((source / "examples" / "library").glob("*.txt")):
        shutil.copy2(path, library / path.name)
    print(f"synced {len(list(library.glob('*.txt')))} samples -> {library.relative_to(ROOT)}")


def main() -> int:
    parser = argparse.ArgumentParser(description="同步 image-cot-gen 提示词包")
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE, help="skill 源目录")
    args = parser.parse_args()
    if not args.source.is_dir():
        print(f"找不到 skill 源目录：{args.source}")
        return 1
    sync(args.source)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
