"""模式路由：关键词优先级命中即止，命中依据可回溯。"""

from __future__ import annotations

import random
from dataclasses import dataclass

from image_prompt_cli.modes.registry import MODES, PRIORITY

FREE_MODE_KEYWORDS: tuple[str, ...] = ("自由模式", "随机模式", "free mode")


@dataclass(frozen=True)
class RouteResult:
    mode: str
    source: str
    matched: tuple[str, ...] = ()


def route(
    input_text: str,
    idea: str = "",
    forced: str = "",
    seed: int | None = None,
) -> RouteResult:
    """按 image-cot-gen 的优先级表选择模式。

    优先级：multi-shot > few-shot > xiezhen > rag > self-consistency > default。
    """
    if forced:
        if forced not in MODES:
            raise ValueError(f"未知模式：{forced}")
        return RouteResult(forced, "指定模式", ())
    haystack = f"{input_text}\n{idea}".lower()
    for keyword in FREE_MODE_KEYWORDS:
        if keyword.lower() in haystack:
            picked = random.Random(seed).choice(list(PRIORITY))
            return RouteResult(picked, "自由模式随机", (keyword,))
    for mode in PRIORITY:
        hits = tuple(word for word in MODES[mode].keywords if word.lower() in haystack)
        if hits:
            return RouteResult(mode, "关键词命中", hits)
    return RouteResult("default", "兜底", ())
