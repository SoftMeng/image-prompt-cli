"""配置解析：.env 文法、环境变量优先级与缺失时报错。"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from image_prompt_cli.config import (
    ConfigError,
    candidate_env_files,
    parse_env_file,
    resolve_config,
    resolve_reasoning_effort,
)
from image_prompt_cli.env import (
    DEFAULT_REASONING_EFFORT,
    MODEL_API_KEY,
    MODEL_BASE_URL,
    MODEL_NAME,
    REASONING_EFFORT,
    REASONING_EFFORTS,
)

ENV_BODY = (
    "MY_OPENAI_PROXY_URL=https://file.example.com/v1\n"
    "MY_OPENAI_API_KEY=file-key\n"
    "MY_OPENAI_MODEL_NAME=file-model\n"
)


def test_parse_env_file_handles_four_writing_styles():
    """裸键值、export 前缀、单引号、双引号四种写法都能解析。"""
    values = parse_env_file(
        "# 注释行\n"
        "\n"
        "MY_OPENAI_PROXY_URL=https://proxy.example.com/v1\n"
        "export MY_OPENAI_API_KEY=plain-key\n"
        "MY_OPENAI_MODEL_NAME='single-quoted'\n"
        'OTHER="double-quoted"\n'
    )
    assert values["MY_OPENAI_PROXY_URL"] == "https://proxy.example.com/v1"
    assert values["MY_OPENAI_API_KEY"] == "plain-key"
    assert values["MY_OPENAI_MODEL_NAME"] == "single-quoted"
    assert values["OTHER"] == "double-quoted"


def test_parse_env_file_skips_comments_blank_and_malformed_lines():
    """注释行、空行与没有等号的行都被跳过。"""
    values = parse_env_file("# 注释\n\n   \nNO_EQUALS_SIGN\nA=1\n")
    assert values == {"A": "1"}


def test_parse_env_file_keeps_hash_inside_quotes():
    """引号内的 # 不当注释处理。"""
    values = parse_env_file('TOKEN="abc#123"\n')
    assert values["TOKEN"] == "abc#123"


def test_candidate_env_files_returns_only_explicit_when_given():
    """显式指定时候选列表只有它自己。"""
    explicit = Path("/tmp/some.env")
    assert candidate_env_files(explicit) == [explicit]


def test_resolve_config_prefers_environ_when_all_three_present(tmp_path, monkeypatch):
    """环境变量三件套齐全时配置全部来自环境变量。"""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "argv", [str(tmp_path / "app.py")])
    config = resolve_config(
        environ={
            MODEL_BASE_URL: "https://env.example.com/v1",
            MODEL_API_KEY: "env-key",
            MODEL_NAME: "env-model",
        }
    )
    assert config.base_url == "https://env.example.com/v1"
    assert config.api_key == "env-key"
    assert config.model == "env-model"
    assert config.source.count("环境变量") == 3


def test_resolve_config_falls_back_to_env_file_for_missing_variables(tmp_path):
    """环境变量只有一部分时，其余变量回落 .env 文件。"""
    env_file = tmp_path / ".env"
    env_file.write_text(ENV_BODY, encoding="utf-8")
    config = resolve_config(explicit=env_file, environ={MODEL_BASE_URL: "https://env.example.com/v1"})
    assert config.base_url == "https://env.example.com/v1"
    assert config.api_key == "file-key"
    assert config.model == "file-model"
    assert "环境变量" in config.source
    assert ".env" in config.source


def test_resolve_config_uses_env_file_when_environ_is_empty(tmp_path):
    """环境变量为空时三项全部取自 .env。"""
    env_file = tmp_path / ".env"
    env_file.write_text(ENV_BODY, encoding="utf-8")
    config = resolve_config(explicit=env_file, environ={})
    assert config.base_url == "https://file.example.com/v1"
    assert config.api_key == "file-key"
    assert config.model == "file-model"


def test_resolve_config_raises_when_nothing_is_configured(tmp_path, monkeypatch):
    """环境变量与 .env 都缺失时抛 ConfigError。"""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "argv", [str(tmp_path / "app.py")])
    with pytest.raises(ConfigError):
        resolve_config(environ={})


def test_resolve_config_raises_for_missing_explicit_env_file(tmp_path):
    """显式指定的 env 文件不存在时抛 ConfigError。"""
    with pytest.raises(ConfigError):
        resolve_config(explicit=tmp_path / "not-here.env", environ={})


def write_effort_env(path: Path, value: str = "") -> Path:
    """写一份带推理深度变量的 .env。"""
    body = ENV_BODY if not value else f"{ENV_BODY}{REASONING_EFFORT}={value}\n"
    path.write_text(body, encoding="utf-8")
    return path


def test_resolve_reasoning_effort_defaults_to_low(tmp_path):
    """命令行与环境都没有时回落默认 low。"""
    env_file = write_effort_env(tmp_path / ".env")
    assert resolve_reasoning_effort("", explicit=env_file, environ={}) == DEFAULT_REASONING_EFFORT
    assert DEFAULT_REASONING_EFFORT == "low"


def test_resolve_reasoning_effort_reads_env_file(tmp_path):
    """环境变量缺失时取 .env 里的同名变量。"""
    env_file = write_effort_env(tmp_path / ".env", "high")
    assert resolve_reasoning_effort("", explicit=env_file, environ={}) == "high"


def test_resolve_reasoning_effort_prefers_environ_over_env_file(tmp_path):
    """环境变量优先于 .env 文件。"""
    env_file = write_effort_env(tmp_path / ".env", "high")
    effort = resolve_reasoning_effort("", explicit=env_file, environ={REASONING_EFFORT: "medium"})
    assert effort == "medium"


def test_resolve_reasoning_effort_prefers_cli_over_environ(tmp_path):
    """命令行优先于环境变量。"""
    env_file = write_effort_env(tmp_path / ".env", "high")
    effort = resolve_reasoning_effort("xhigh", explicit=env_file, environ={REASONING_EFFORT: "medium"})
    assert effort == "xhigh"


def test_resolve_reasoning_effort_accepts_every_allowed_value(tmp_path):
    """合法取值都能解析；none 归一为 None（不发送该字段）。"""
    env_file = write_effort_env(tmp_path / ".env")
    for value in REASONING_EFFORTS:
        effort = resolve_reasoning_effort(value, explicit=env_file, environ={})
        assert effort == (None if value == "none" else value)


def test_resolve_reasoning_effort_rejects_invalid_cli_value(tmp_path):
    """命令行取值非法时抛 ConfigError。"""
    env_file = write_effort_env(tmp_path / ".env")
    with pytest.raises(ConfigError):
        resolve_reasoning_effort("bogus", explicit=env_file, environ={})


def test_resolve_reasoning_effort_rejects_invalid_environ_value(tmp_path):
    """环境变量取值非法时抛 ConfigError。"""
    env_file = write_effort_env(tmp_path / ".env")
    with pytest.raises(ConfigError):
        resolve_reasoning_effort("", explicit=env_file, environ={REASONING_EFFORT: "bogus"})


def test_resolve_reasoning_effort_rejects_invalid_env_file_value(tmp_path):
    """.env 里的取值非法时抛 ConfigError。"""
    env_file = write_effort_env(tmp_path / ".env", "bogus")
    with pytest.raises(ConfigError):
        resolve_reasoning_effort("", explicit=env_file, environ={})
