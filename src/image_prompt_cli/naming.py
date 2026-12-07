"""交付物文件名渲染：占位符替换 + 文件系统净化。"""

from __future__ import annotations

import re
from datetime import datetime

_PLACEHOLDER = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}")
_ILLEGAL = re.compile(r'[\\/:*?"<>|\r\n\t]+')
_MAX_LENGTH = 80


class FilenameError(ValueError):
    """文件名模板不合法。"""


def sanitize_filename(name: str) -> str:
    """去掉文件系统不允许的字符，折叠空白，限长。"""
    cleaned = _ILLEGAL.sub("-", name)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    cleaned = cleaned.strip(". ")
    return cleaned[:_MAX_LENGTH]


def render_filename(
    template: str,
    *,
    desc: str,
    mode: str,
    ext: str,
    moment: datetime,
) -> str:
    """渲染文件名模板。

    支持占位符：yyyyMMddHHmmss、date、time、desc、mode、ext。
    """
    context = {
        "yyyyMMddHHmmss": moment.strftime("%Y%m%d%H%M%S"),
        "date": moment.strftime("%Y%m%d"),
        "time": moment.strftime("%H%M%S"),
        "desc": desc,
        "mode": mode,
        "ext": ext,
    }
    unknown: list[str] = []

    def replace(match: re.Match[str]) -> str:
        key = match.group(1)
        if key not in context:
            unknown.append(key)
            return ""
        return context[key]

    rendered = _PLACEHOLDER.sub(replace, template)
    if unknown:
        raise FilenameError(f"未知的文件名占位符：{'、'.join(sorted(set(unknown)))}")
    cleaned = sanitize_filename(rendered)
    if not cleaned:
        raise FilenameError("文件名模板渲染后为空")
    return cleaned
