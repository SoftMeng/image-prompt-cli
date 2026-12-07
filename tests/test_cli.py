"""命令行入口：推理深度参数、退出码与请求体。"""

from __future__ import annotations

from pathlib import Path

import pytest
from typer.testing import CliRunner

from image_prompt_cli.cli import app
from image_prompt_cli.env import MODEL_API_KEY, MODEL_BASE_URL, MODEL_NAME, REASONING_EFFORT

ENV_BODY = (
    "MY_OPENAI_PROXY_URL=https://fake.local/v1\n"
    "MY_OPENAI_API_KEY=fake-key\n"
    "MY_OPENAI_MODEL_NAME=fake-model\n"
)

INPUT_TEXT = "一位女性站在黄昏街道上"


@pytest.fixture(autouse=True)
def clean_host_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """清掉宿主环境里的模型与推理深度变量，保证取值只来自 .env 与命令行。"""
    for name in (MODEL_BASE_URL, MODEL_API_KEY, MODEL_NAME, REASONING_EFFORT):
        monkeypatch.delenv(name, raising=False)


@pytest.fixture
def runner() -> CliRunner:
    """typer 的命令行运行器。"""
    return CliRunner()


@pytest.fixture
def env_file(tmp_path: Path) -> Path:
    """一份指向假端点的 .env。"""
    path = tmp_path / ".env"
    path.write_text(ENV_BODY, encoding="utf-8")
    return path


def invoke(runner: CliRunner, tmp_path: Path, env_file: Path, *extra: str):
    """按固定参数调用 CLI，extra 里放额外的命令行选项。"""
    return runner.invoke(
        app,
        [
            "--workspace",
            str(tmp_path / "ws"),
            "--input",
            INPUT_TEXT,
            "--env-file",
            str(env_file),
            *extra,
        ],
    )


def test_invalid_reasoning_effort_exits_with_usage_error(runner, tmp_path, env_file):
    """--reasoning-effort 取值非法时退出码 2。"""
    result = invoke(runner, tmp_path, env_file, "--reasoning-effort", "bogus")
    assert result.exit_code == 2


def test_reasoning_effort_is_sent_in_request_body(
    runner, tmp_path, env_file, llm_stub, make_doc_payload, dumps
):
    """--reasoning-effort high 时请求体里的 reasoning_effort 为 high。"""
    llm_stub.queue(dumps(make_doc_payload()))
    result = invoke(runner, tmp_path, env_file, "--reasoning-effort", "high")

    assert result.exit_code == 0
    assert llm_stub.calls[0]["body"]["reasoning_effort"] == "high"


def test_default_reasoning_effort_is_low(
    runner, tmp_path, env_file, llm_stub, make_doc_payload, dumps
):
    """不传 --reasoning-effort 时请求体里的 reasoning_effort 为 low。"""
    llm_stub.queue(dumps(make_doc_payload()))
    result = invoke(runner, tmp_path, env_file)

    assert result.exit_code == 0
    assert llm_stub.calls[0]["body"]["reasoning_effort"] == "low"


def test_reasoning_effort_none_omits_field(
    runner, tmp_path, env_file, llm_stub, make_doc_payload, dumps
):
    """--reasoning-effort none 时请求体不含 reasoning_effort 字段。"""
    llm_stub.queue(dumps(make_doc_payload()))
    result = invoke(runner, tmp_path, env_file, "--reasoning-effort", "none")

    assert result.exit_code == 0
    assert "reasoning_effort" not in llm_stub.calls[0]["body"]
