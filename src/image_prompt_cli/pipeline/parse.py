"""容错 JSON 解析：剥离推理段与代码围栏，必要时按括号匹配提取对象。"""

from __future__ import annotations

import json
import re
from typing import Any

_FENCE = re.compile(r"```(?:json)?\s*(.*?)```", re.S)
_THINK_BLOCK = re.compile(r"<think>.*?</think>", re.S | re.I)
_THINK_CLOSE = re.compile(r"</think>", re.I)


def strip_reasoning(raw: str) -> str:
    """去掉推理模型的思考段（成对的与未闭合的）。"""
    text = _THINK_BLOCK.sub("", raw)
    if _THINK_CLOSE.search(text):
        text = _THINK_CLOSE.split(text, 1)[1]
    return text.strip()


def _extract_brace(text: str) -> Any:
    start = text.find("{")
    end = text.rfind("}")
    if start < 0 or end <= start:
        raise ValueError(f"未找到 JSON 对象：{text[:200]}")
    return json.loads(text[start : end + 1])


def parse_json_object(raw: str) -> dict[str, Any]:
    """从模型响应中取出 JSON 对象。"""
    text = strip_reasoning(raw)
    match = _FENCE.search(text)
    if match:
        text = match.group(1).strip()
    try:
        payload = json.loads(text)
    except json.JSONDecodeError:
        payload = _extract_brace(text)
    if not isinstance(payload, dict):
        raise ValueError(f"响应不是 JSON 对象：{type(payload).__name__}")
    return payload
