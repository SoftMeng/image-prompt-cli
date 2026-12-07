"""文件名渲染与净化。"""

from __future__ import annotations

from datetime import datetime

import pytest

from image_prompt_cli.naming import FilenameError, render_filename, sanitize_filename

MOMENT = datetime(2026, 1, 1, 12, 0, 0)


def test_render_filename_supports_all_placeholders():
    """六种占位符都按预期替换。"""
    name = render_filename(
        "${yyyyMMddHHmmss}-${date}-${time}-${desc}-${mode}-${ext}",
        desc="夜色人像",
        mode="xiezhen",
        ext="md",
        moment=MOMENT,
    )
    assert name == "20260101120000-20260101-120000-夜色人像-xiezhen-md"


def test_render_filename_default_shape_is_timestamp_then_desc():
    """默认模板产出 时间戳-描述 的形状。"""
    name = render_filename(
        "${yyyyMMddHHmmss}-${desc}", desc="黄昏街角", mode="default", ext="md", moment=MOMENT
    )
    assert name == "20260101120000-黄昏街角"


def test_render_filename_rejects_unknown_placeholder():
    """未知占位符抛 FilenameError。"""
    with pytest.raises(FilenameError):
        render_filename("${unknown}", desc="d", mode="m", ext="md", moment=MOMENT)


def test_render_filename_rejects_empty_result():
    """渲染结果为空时抛 FilenameError。"""
    with pytest.raises(FilenameError):
        render_filename("", desc="d", mode="m", ext="md", moment=MOMENT)


def test_sanitize_filename_replaces_illegal_characters_with_dash():
    """文件系统非法字符统一替换成 -。"""
    assert sanitize_filename('a/b\\c:d*e?f"g<h>i|j') == "a-b-c-d-e-f-g-h-i-j"


def test_sanitize_filename_replaces_newlines_with_dash():
    """换行与回车替换成 -。"""
    assert sanitize_filename("line1\nline2\r\nline3") == "line1-line2-line3"


def test_sanitize_filename_collapses_whitespace():
    """连续空白折叠成单个空格，首尾空白去掉。"""
    assert sanitize_filename("a    b   c") == "a b c"
    assert sanitize_filename("  padded  ") == "padded"


def test_sanitize_filename_limits_length_to_80():
    """净化结果最长 80 字符。"""
    assert len(sanitize_filename("x" * 200)) == 80
