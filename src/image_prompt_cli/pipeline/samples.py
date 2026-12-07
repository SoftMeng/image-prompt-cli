"""参考样本选取：few-shot 优先用户样本，multi-shot 从样本库随机抽取。"""

from __future__ import annotations

import random
from dataclasses import dataclass
from pathlib import Path

LIBRARY_DIR = Path(__file__).resolve().parent.parent / "examples" / "library"

USER_SAMPLE_MIN_CHARS = 120


@dataclass(frozen=True)
class Sample:
    name: str
    text: str


def library_samples() -> list[Sample]:
    """读取随包分发的样本库。"""
    return [
        Sample(path.stem, path.read_text(encoding="utf-8").strip())
        for path in sorted(LIBRARY_DIR.glob("few-shot-example_*.txt"))
    ]


def pick_sample(seed: int | None = None) -> Sample:
    """随机抽取一份样本；给定 seed 可复现。"""
    samples = library_samples()
    if not samples:
        raise FileNotFoundError(f"样本库为空：{LIBRARY_DIR}")
    return random.Random(seed).choice(samples)


def has_user_sample(input_text: str) -> bool:
    """输入够长时视为用户贴了参考样本，交给模型自行拆解。"""
    return len(input_text.strip()) >= USER_SAMPLE_MIN_CHARS
