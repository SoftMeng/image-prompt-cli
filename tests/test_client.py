"""LLM 客户端：请求体构造、400 降级链与响应异常分类。"""

from __future__ import annotations

import pytest

from image_prompt_cli.llm.client import LLMClient, LLMError, LLMUnsupportedOption


def test_chat_sends_reasoning_fields_with_default_max_tokens(http_script, fake_config):
    """请求体带 reasoning_effort、reasoning_split 与默认 max_tokens=32768。"""
    http_script.queue(http_script.ok("答案"))
    client = LLMClient(fake_config)
    try:
        assert client.chat("系统", "用户", reasoning_effort="high") == "答案"
    finally:
        client.close()

    body = http_script.calls[0]["body"]
    assert body["reasoning_effort"] == "high"
    assert body["reasoning_split"] is True
    assert body["max_tokens"] == 32768
    assert client.max_tokens == 32768


def test_chat_omits_reasoning_fields_when_not_requested(http_script, fake_config):
    """不传 reasoning_effort、reasoning_split=False 时请求体不带这两个字段。"""
    http_script.queue(http_script.ok("答案"))
    client = LLMClient(fake_config)
    try:
        client.chat("系统", "用户", reasoning_split=False)
    finally:
        client.close()

    body = http_script.calls[0]["body"]
    assert "reasoning_effort" not in body
    assert "reasoning_split" not in body


def test_invalid_reasoning_effort_raises_unsupported_without_retry(http_script, fake_config):
    """400 且消息含 invalid reasoning_effort 时抛 LLMUnsupportedOption 且不降级重试。"""
    http_script.queue(http_script.error(400, "invalid reasoning_effort: only low is supported"))
    client = LLMClient(fake_config)
    try:
        with pytest.raises(LLMUnsupportedOption):
            client.chat("系统", "用户", reasoning_effort="high")
    finally:
        client.close()

    assert http_script.call_count == 1
    assert client.dropped_fields == set()


def test_rejected_reasoning_effort_value_raises_unsupported_without_retry(
    http_script, fake_config
):
    """400 且消息表示取值被拒（不必字面写 invalid reasoning_effort）时同样报错不重试。"""
    http_script.queue(
        http_script.error(400, "unsupported value: reasoning_effort must be one of low, medium")
    )
    client = LLMClient(fake_config)
    try:
        with pytest.raises(LLMUnsupportedOption):
            client.chat("系统", "用户", reasoning_effort="xhigh")
    finally:
        client.close()

    assert http_script.call_count == 1
    assert client.dropped_fields == set()


def test_unknown_reasoning_effort_parameter_is_dropped_then_retried(http_script, fake_config):
    """400 且消息表示字段不认时降级去掉字段重试成功。"""
    http_script.queue(
        http_script.error(400, "unknown parameter: reasoning_effort"),
        http_script.ok("答案"),
    )
    client = LLMClient(fake_config)
    try:
        assert client.chat("系统", "用户", reasoning_effort="high") == "答案"
    finally:
        client.close()

    assert http_script.call_count == 2
    assert client.dropped_fields == {"reasoning_effort"}
    assert "reasoning_effort" not in http_script.calls[1]["body"]


def test_unsupported_reasoning_effort_field_is_dropped_then_retried(http_script, fake_config):
    """400 且消息提到 reasoning_effort（不是 invalid）时去掉字段重试成功。"""
    http_script.queue(
        http_script.error(400, "unsupported parameter: reasoning_effort"),
        http_script.ok("答案"),
    )
    client = LLMClient(fake_config)
    try:
        assert client.chat("系统", "用户", reasoning_effort="high") == "答案"
    finally:
        client.close()

    assert http_script.call_count == 2
    assert client.dropped_fields == {"reasoning_effort"}
    assert http_script.calls[0]["body"]["reasoning_effort"] == "high"
    assert "reasoning_effort" not in http_script.calls[1]["body"]


def test_truncated_response_raises_llm_error(http_script, fake_config):
    """finish_reason=length 时抛 LLMError。"""
    http_script.queue(http_script.ok("半截", finish_reason="length"))
    client = LLMClient(fake_config)
    try:
        with pytest.raises(LLMError):
            client.chat("系统", "用户")
    finally:
        client.close()


def test_reasoning_content_length_is_recorded(http_script, fake_config):
    """reasoning_content 的长度记到 last_reasoning_chars。"""
    http_script.queue(http_script.ok("答案", reasoning_content="思考过程"))
    client = LLMClient(fake_config)
    try:
        client.chat("系统", "用户")
    finally:
        client.close()

    assert client.last_reasoning_chars == len("思考过程")
