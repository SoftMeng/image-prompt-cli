"""模式注册表：模式定义、触发关键词与提示词文件。"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ModeSpec:
    name: str
    label: str
    prompt_file: str
    keywords: tuple[str, ...]


PRIORITY: tuple[str, ...] = (
    "multi-shot",
    "few-shot",
    "xiezhen",
    "rag",
    "self-consistency",
    "default",
)

MODES: dict[str, ModeSpec] = {
    "multi-shot": ModeSpec(
        name="multi-shot",
        label="多样本思维链",
        prompt_file="mode-multi-shot.md",
        keywords=(
            "multi-shot",
            "多样本",
            "随机抽取",
            "抽取一个样本",
            "给我一个样本",
            "从库里抽",
            "random sample",
            "pick one",
            "sample pool",
        ),
    ),
    "few-shot": ModeSpec(
        name="few-shot",
        label="少样本思维链",
        prompt_file="mode-few-shot.md",
        keywords=(
            "few-shot",
            "按这个风格",
            "照这个",
            "这个样本",
            "参考这段提示词",
            "模仿这段",
        ),
    ),
    "xiezhen": ModeSpec(
        name="xiezhen",
        label="写真摄影",
        prompt_file="mode-xiezhen.md",
        keywords=(
            "写真",
            "摄影",
            "人像",
            "时装",
            "街拍",
            "棚拍",
            "妆面",
            "胶片",
            "直闪",
            "柔雾",
            "bloom",
            "富士",
            "尼康",
            "canon",
            "portrait",
            "photography",
            "film",
            "vintage",
            "cinematic",
            "editorial",
            "fashion",
            "lookbook",
            "campaign",
        ),
    ),
    "rag": ModeSpec(
        name="rag",
        label="检索增强",
        prompt_file="mode-rag.md",
        keywords=("rag", "向量检索", "找相似", "相似样本", "库里找", "检索样本"),
    ),
    "self-consistency": ModeSpec(
        name="self-consistency",
        label="自洽性多路径",
        prompt_file="mode-self-consistency.md",
        keywords=(
            "self-consistency",
            "自洽",
            "多路径",
            "三角心智",
            "多个候选",
            "3 个候选",
            "选出最出彩",
            "拒绝保守",
            "多方案对比",
            "自由创作",
            "发散",
            "多样性",
            "不要保守",
        ),
    ),
    "default": ModeSpec(name="default", label="通用 5 段式", prompt_file="mode-default.md", keywords=()),
}
