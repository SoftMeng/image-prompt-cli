"""LLM 配置解析：环境变量优先，其次 CLI 同目录的 .env。"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from image_prompt_cli.env import (
    DEFAULT_REASONING_EFFORT,
    REASONING_EFFORT,
    REASONING_EFFORTS,
    REQUIRED_MODEL_VARS,
)
from image_prompt_cli.models import LLMConfig


class ConfigError(RuntimeError):
    """配置缺失或不合法。"""


def parse_env_file(text: str) -> dict[str, str]:
    """解析 .env 文本：忽略空行与注释，剥离 export 前缀、引号与未加引号值的行尾注释。"""
    values: dict[str, str] = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export ") :].strip()
        if "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        else:
            if value.startswith("#"):
                value = ""
            else:
                comment = value.find(" #")
                if comment >= 0:
                    value = value[:comment].strip()
        if key:
            values[key] = value
    return values


def candidate_env_files(explicit: Path | None) -> list[Path]:
    """候选 .env 顺序：显式指定 → 可执行文件同目录 → 当前工作目录。"""
    if explicit is not None:
        return [explicit]
    return [
        Path(sys.argv[0]).resolve().parent / ".env",
        Path.cwd() / ".env",
    ]


def resolve_config(explicit: Path | None = None, environ: dict[str, str] | None = None) -> LLMConfig:
    """逐个变量取值：环境变量优先，缺失的回落 .env。"""
    env = os.environ if environ is None else environ
    file_values: dict[str, str] = {}
    file_sources: dict[str, str] = {}
    for path in candidate_env_files(explicit):
        if not path.is_file():
            if explicit is not None:
                raise ConfigError(f"指定的 env 文件不存在：{path}")
            continue
        values = parse_env_file(path.read_text(encoding="utf-8"))
        for key, value in values.items():
            if key not in file_values:
                file_values[key] = value
                file_sources[key] = str(path)

    resolved: dict[str, str] = {}
    origins: dict[str, str] = {}
    for name in REQUIRED_MODEL_VARS:
        if env.get(name, "").strip():
            resolved[name] = env[name].strip()
            origins[name] = "环境变量"
        elif file_values.get(name, "").strip():
            resolved[name] = file_values[name].strip()
            origins[name] = f".env({file_sources[name]})"

    missing = [name for name in REQUIRED_MODEL_VARS if name not in resolved]
    if missing:
        raise ConfigError(
            f"缺少模型配置：{'、'.join(missing)}。\n"
            f"配置方式一：设置环境变量 {'、'.join(REQUIRED_MODEL_VARS)}\n"
            "配置方式二：在 CLI 同目录放一个 .env，写入以上三个变量"
        )
    return LLMConfig(
        base_url=resolved[REQUIRED_MODEL_VARS[0]],
        api_key=resolved[REQUIRED_MODEL_VARS[1]],
        model=resolved[REQUIRED_MODEL_VARS[2]],
        source="；".join(f"{name}←{origins[name]}" for name in REQUIRED_MODEL_VARS),
    )


def resolve_reasoning_effort(
    cli_value: str = "",
    explicit: Path | None = None,
    environ: dict[str, str] | None = None,
) -> str | None:
    """思考深度：命令行优先，其次 .env/env 变量，缺省 low；none 表示不向端点发送该字段。"""
    env = os.environ if environ is None else environ
    candidates: list[tuple[str, str]] = []
    if cli_value.strip():
        candidates.append(("命令行", cli_value.strip()))
    if env.get(REASONING_EFFORT, "").strip():
        candidates.append((REASONING_EFFORT, env[REASONING_EFFORT].strip()))
    else:
        for path in candidate_env_files(explicit):
            if not path.is_file():
                if explicit is not None:
                    raise ConfigError(f"指定的 env 文件不存在：{path}")
                continue
            values = parse_env_file(path.read_text(encoding="utf-8"))
            if values.get(REASONING_EFFORT, "").strip():
                candidates.append((f".env({path})", values[REASONING_EFFORT].strip()))
                break

    if not candidates:
        return DEFAULT_REASONING_EFFORT
    origin, value = candidates[0]
    if value not in REASONING_EFFORTS:
        raise ConfigError(
            f"{origin} 的 reasoning_effort 取值非法：{value}"
            f"（可选 {'/'.join(REASONING_EFFORTS)}）"
        )
    return None if value == "none" else value
