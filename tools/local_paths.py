"""产物脱敏：把本机绝对路径换成可入库的相对标记。"""

from __future__ import annotations

from pathlib import Path
from typing import Any


def sanitize_text(text: str, root: Path | None = None) -> str:
    """仓库根替换为 <repo>，其余用户主目录路径替换为 ~。"""
    result = text
    if root is not None:
        result = result.replace(str(root), "<repo>")
    home = str(Path.home())
    if home and home != "/":
        result = result.replace(home, "~")
    return result


def sanitize_obj(obj: Any, root: Path | None = None) -> Any:
    """递归脱敏字典与列表里的所有字符串。"""
    if isinstance(obj, str):
        return sanitize_text(obj, root)
    if isinstance(obj, dict):
        return {key: sanitize_obj(value, root) for key, value in obj.items()}
    if isinstance(obj, list):
        return [sanitize_obj(item, root) for item in obj]
    return obj
