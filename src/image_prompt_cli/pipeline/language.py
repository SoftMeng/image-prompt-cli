"""输出语种判定：按输入语种决定产出语种，并生成注入提示词的语种指令。"""

from __future__ import annotations

import re

CJK_PATTERN = re.compile(r"[一-鿿]")
LATIN_PATTERN = re.compile(r"[A-Za-z]")

CHINESE = "中文"
ENGLISH = "英文"


def detect_language(text: str) -> str:
    """按字符占比判定输入语种：拉丁字母达汉字两倍判英文，否则中文。"""
    han = len(CJK_PATTERN.findall(text))
    latin = len(LATIN_PATTERN.findall(text))
    return ENGLISH if latin >= 2 * han and latin > 0 else CHINESE


def language_directive(language: str) -> str:
    """本次运行的输出语种指令，写成目标语言本身，追加在提示词末尾。"""
    if language == ENGLISH:
        return (
            "## Output language\n\n"
            "Unless the user explicitly asks for another language, produce the entire output "
            "in English: the thinking section, the five visual-element section names and their "
            "content, and the final prompt. If a reference sample exists, follow the sample's "
            "language instead.\n\n"
            "The five section names must also be in English, in this order: "
            "Subject (the person or the main object; a concrete subject name is allowed here), "
            "Outfit, Environment, Composition & Camera, Atmosphere & Texture."
        )
    return (
        "## 本次输出语言\n\n"
        "用户未明确指定语言时，本次输出全部使用中文：思考过程、5 个视觉要素的段名与内容、"
        "最终提示词。存在参考样本时跟随样本语种。"
    )
