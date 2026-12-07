"""自洽性模式：三条气质路径并行生成，再用评估矩阵选优。"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

from image_prompt_cli.llm.client import LLMClient
from image_prompt_cli.models import PromptDoc
from image_prompt_cli.pipeline.parse import parse_json_object

PATHS: tuple[tuple[str, str], ...] = (
    ("A", "大胆且自由的发散创意：不受常规约束，追求视觉惊喜与突破。"),
    ("B", "自媒体视觉冲击力：3 秒抓眼、爆款逻辑、强传播力、辨识度高。"),
    ("C", "专业艺术工作者：构图严谨、内敛克制但有感染力、靠可见的摄影手段而非摄影家人名建立专业感。"),
)

JUDGE_SYSTEM = """你是文生图提示词的评审，只输出一个 JSON 对象，不要输出任何其他内容：
{"winner": 1 或 2 或 3, "reason": "选择理由，不超过 60 字"}"""

JUDGE_INSTRUCTION = """## 三路径候选

{候选}

## 你的任务
按评估矩阵给三个候选打分：视觉感染力 / 情感共鸣 / 独特性。
拒绝"三个都安全"的中间路线，选出最出彩的一个。只输出 JSON 对象。"""


@dataclass
class ConsistencyOutcome:
    doc: PromptDoc
    winner: int
    reason: str
    candidates: list[PromptDoc] = field(default_factory=list)
    raws: list[str] = field(default_factory=list)


def run_consistency(
    client: LLMClient,
    system: str,
    user: str,
    images: list[Path] | None = None,
    *,
    reasoning_effort: str | None = None,
) -> ConsistencyOutcome:
    """三路径并行 → 评估选优。"""
    raws: list[str] = []

    def generate(directive: str) -> PromptDoc:
        from image_prompt_cli.pipeline.run import doc_from_response

        raw = client.chat(
            f"{system}\n\n## 本次创作路径\n\n{directive}",
            user,
            images,
            reasoning_effort=reasoning_effort,
        )
        raws.append(raw)
        return doc_from_response(raw)

    with ThreadPoolExecutor(max_workers=len(PATHS)) as pool:
        futures = [pool.submit(generate, directive) for _, directive in PATHS]
        candidates = [future.result() for future in futures]

    winner, reason = _judge(client, candidates, raws, reasoning_effort)
    doc = candidates[winner - 1]
    doc.thinking = f"{doc.thinking.strip()}\n\n三路径评估：{reason}".strip()
    return ConsistencyOutcome(doc=doc, winner=winner, reason=reason, candidates=candidates, raws=raws)


def _judge(
    client: LLMClient,
    candidates: list[PromptDoc],
    raws: list[str],
    reasoning_effort: str | None = None,
) -> tuple[int, str]:
    listed = "\n\n".join(
        f"### 候选 {index}（路径 {PATHS[index - 1][0]}）\n{doc.final_prompt}"
        for index, doc in enumerate(candidates, 1)
    )
    try:
        raw = client.chat(
            JUDGE_SYSTEM,
            JUDGE_INSTRUCTION.format(候选=listed),
            json_mode=True,
            reasoning_effort=reasoning_effort,
        )
        raws.append(raw)
        payload = parse_json_object(raw)
        winner = int(payload.get("winner", 1))
        reason = str(payload.get("reason", "")).strip()
    except (ValueError, TypeError):
        winner, reason = 1, "评估失败，回退到路径 A"
    if winner < 1 or winner > len(candidates):
        winner, reason = 1, "评估结果越界，回退到路径 A"
    return winner, reason
