"""模型响应的容错 JSON 解析。"""

from __future__ import annotations

import pytest

from image_prompt_cli.pipeline.parse import parse_json_object, strip_reasoning


def test_strip_reasoning_removes_paired_think_block():
    """成对的 <think>...</think> 整段被去掉。"""
    assert strip_reasoning("<think>先推理一下</think>最终答案") == "最终答案"


def test_strip_reasoning_removes_unclosed_think_block():
    """未闭合的 </think> 之后的内容被保留，前面的推理被丢掉。"""
    assert strip_reasoning("先推理一下</think>最终答案") == "最终答案"


def test_strip_reasoning_keeps_plain_text():
    """普通文本原样返回（去掉首尾空白）。"""
    assert strip_reasoning("  普通文本  ") == "普通文本"


def test_parse_json_object_reads_plain_json():
    """裸 JSON 直接解析。"""
    payload = parse_json_object('{"title": "标题", "value": 1}')
    assert payload["title"] == "标题"
    assert payload["value"] == 1


def test_parse_json_object_reads_fenced_json():
    """```json 围栏包裹的 JSON 能解析。"""
    raw = '```json\n{"title": "标题", "value": 2}\n```'
    assert parse_json_object(raw)["value"] == 2


def test_parse_json_object_reads_bare_fence():
    """不带 json 标记的围栏也能解析。"""
    raw = '```\n{"title": "标题"}\n```'
    assert parse_json_object(raw)["title"] == "标题"


def test_parse_json_object_extracts_json_embedded_in_text():
    """被思考文本包裹后仍能提取内嵌花括号里的 JSON。"""
    raw = '好的，结果如下：\n<think>先想一下</think>\n{"title": "标题", "value": 3}'
    payload = parse_json_object(raw)
    assert payload["title"] == "标题"
    assert payload["value"] == 3


def test_parse_json_object_rejects_invalid_input():
    """非法输入抛 ValueError。"""
    with pytest.raises(ValueError):
        parse_json_object("这里没有任何 JSON")


def test_parse_json_object_rejects_non_object_json():
    """JSON 数组不是对象，抛 ValueError。"""
    with pytest.raises(ValueError):
        parse_json_object("[1, 2, 3]")
