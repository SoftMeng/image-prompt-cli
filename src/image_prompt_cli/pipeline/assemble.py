"""提示词组装：基础包 + 模式知识 + 用户诉求 + 参考样本。"""

from __future__ import annotations

from pathlib import Path

from image_prompt_cli.modes.registry import MODES
from image_prompt_cli.pipeline.language import language_directive
from image_prompt_cli.pipeline.samples import Sample

PROMPTS_DIR = Path(__file__).resolve().parent.parent / "prompts"


def load_base_prompt() -> str:
    return (PROMPTS_DIR / "base.md").read_text(encoding="utf-8")


def load_mode_prompt(mode: str) -> str:
    return (PROMPTS_DIR / MODES[mode].prompt_file).read_text(encoding="utf-8")


def load_dimensions_prompt() -> str:
    return (PROMPTS_DIR / "subject-dimensions.md").read_text(encoding="utf-8")


def build_system_prompt(mode: str, language: str = "") -> str:
    """基础包 + 维度表 + 模式包；末尾追加本次输出语种指令。"""
    parts = [load_base_prompt(), load_dimensions_prompt(), load_mode_prompt(mode)]
    if language:
        parts.append(language_directive(language))
    return "\n\n---\n\n".join(parts)


def build_user_prompt(
    input_text: str,
    idea: str,
    samples: list[Sample],
    image_count: int,
) -> str:
    blocks = ["## 用户诉求\n\n" + (input_text.strip() or "（用户未给出具体诉求，请自由发挥并主动定一个方向）")]
    if idea.strip():
        blocks.append("## 意图澄清\n\n" + idea.strip())
    if samples:
        listed = "\n\n".join(
            f"### 参考样本 {index}：{sample.name}\n\n{sample.text}"
            for index, sample in enumerate(samples, 1)
        )
        blocks.append(
            "## 参考样本\n\n"
            "只模仿样本的视觉 DNA、句式骨架与风格气质，主题按用户诉求重写。\n\n" + listed
        )
    if image_count:
        blocks.append(
            "## 参考图\n\n"
            f"共 {image_count} 张，按发送顺序编号为参考图 1 到参考图 {image_count}。"
            "请在思考过程中说明每张图承担的作用（主体参考 / 构图参考 / 色彩参考 / 风格参考）。"
        )
    return "\n\n".join(blocks)
