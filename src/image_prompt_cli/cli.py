"""命令行入口：参数 → 编排 → 产物落盘。"""

from __future__ import annotations

from pathlib import Path

import typer
from pydantic import ValidationError
from rich.console import Console
from rich.table import Table

from image_prompt_cli import __version__
from image_prompt_cli.config import ConfigError, resolve_config, resolve_reasoning_effort
from image_prompt_cli.llm.client import (
    LLMError,
    LLMTimeout,
    LLMUnavailable,
    LLMUnsupportedOption,
)
from image_prompt_cli.models import LLMConfig, RequestSpec
from image_prompt_cli.naming import FilenameError
from image_prompt_cli.pipeline.run import RunError, execute, prepare

app = typer.Typer(add_completion=False, help="文生图提示词生成 CLI（image-cot-gen 方法论）")
console = Console()

EXIT_OK = 0
EXIT_RUN_FAILED = 1
EXIT_USAGE = 2
EXIT_UNAVAILABLE = 3
EXIT_TIMEOUT = 4


@app.command()
def generate(
    workspace: Path = typer.Option(None, "--workspace", help="工作空间目录，交付物与中间产物都写在这里"),
    input_text: str = typer.Option("", "--input", help="用户原始诉求"),
    input_images: list[Path] = typer.Option(None, "--input-images", help="参考图路径，可重复传入"),
    output_format: str = typer.Option("md", "--output-format", help="输出格式：md / txt / json"),
    output_filename_format: str = typer.Option(
        "${yyyyMMddHHmmss}-${desc}", "--output-filename-format", help="交付物文件名模板"
    ),
    idea: str = typer.Option("", "--idea", help="意图澄清，例如让模型自由设计、增加多样性"),
    mode: str = typer.Option("", "--mode", help="强制指定模式，缺省按关键词自动路由"),
    reasoning_effort: str = typer.Option(
        "", "--reasoning-effort", help="模型思考深度：low/medium/high/xhigh/max/none，none 不发送该字段，缺省 low"
    ),
    env_file: Path = typer.Option(None, "--env-file", help="额外的 .env 文件路径"),
    seed: int = typer.Option(None, "--seed", help="随机种子，用于复现抽样"),
    dry_run: bool = typer.Option(False, "--dry-run", help="只打印路由与提示词，不调用模型"),
    version: bool = typer.Option(False, "--version", help="打印版本号"),
) -> None:
    """按 image-cot-gen 的 CoT 方法论生成文生图提示词文档。"""
    if version:
        console.print(__version__)
        raise typer.Exit(EXIT_OK)
    if workspace is None:
        console.print("[red]参数错误[/red] 缺少 --workspace")
        raise typer.Exit(EXIT_USAGE)
    if not input_text.strip():
        console.print("[red]参数错误[/red] 缺少 --input")
        raise typer.Exit(EXIT_USAGE)

    try:
        effort = resolve_reasoning_effort(reasoning_effort, env_file)
    except ConfigError as exc:
        console.print(f"[red]配置错误[/red] {exc}")
        raise typer.Exit(EXIT_USAGE)

    images: list[Path] = []
    for item in input_images or []:
        images.extend(part for part in str(item).split(",") if part.strip())

    request = RequestSpec(
        workspace=workspace,
        input=input_text,
        input_images=[Path(item) for item in images],
        output_format=output_format,
        output_filename_format=output_filename_format,
        idea=idea,
        mode=mode,
        seed=seed,
        reasoning_effort=effort,
    )

    config: LLMConfig | None = None
    if not dry_run:
        try:
            config = resolve_config(env_file)
        except ConfigError as exc:
            console.print(f"[red]配置错误[/red] {exc}")
            raise typer.Exit(EXIT_USAGE)

    try:
        prepared = prepare(request)
    except RunError as exc:
        console.print(f"[red]参数错误[/red] {exc}")
        raise typer.Exit(EXIT_USAGE)
    except ValueError as exc:
        console.print(f"[red]参数错误[/red] {exc}")
        raise typer.Exit(EXIT_USAGE)

    console.print(
        f"[cyan]模式[/cyan] {prepared.route.mode}（{prepared.route.source}）"
        f"{'｜命中：' + '、'.join(prepared.route.matched) if prepared.route.matched else ''}"
        f"｜[cyan]思考深度[/cyan] {effort or 'none（不发送）'}"
    )
    if prepared.samples:
        console.print(
            f"[cyan]参考样本[/cyan] {'、'.join(sample.name for sample in prepared.samples)}"
        )
    console.print(f"[cyan]中间产物[/cyan] {prepared.run_dir}")

    if dry_run:
        console.rule("system prompt")
        console.print(prepared.system_prompt)
        console.rule("user prompt")
        console.print(prepared.user_prompt)
        raise typer.Exit(EXIT_OK)

    assert config is not None
    try:
        result = execute(prepared, config)
    except LLMUnavailable as exc:
        console.print(f"[red]端点不可用[/red] {exc}")
        raise typer.Exit(EXIT_UNAVAILABLE)
    except LLMTimeout as exc:
        console.print(f"[red]请求超时[/red] {exc}")
        raise typer.Exit(EXIT_TIMEOUT)
    except LLMUnsupportedOption as exc:
        console.print(f"[red]端点不接受该配置[/red] {exc}")
        raise typer.Exit(EXIT_USAGE)
    except LLMError as exc:
        console.print(f"[red]调用失败[/red] {exc}")
        raise typer.Exit(EXIT_RUN_FAILED)
    except ValidationError as exc:
        console.print(f"[red]产出结构不合契约[/red] {exc}")
        raise typer.Exit(EXIT_RUN_FAILED)
    except FilenameError as exc:
        console.print(f"[red]参数错误[/red] {exc}")
        raise typer.Exit(EXIT_USAGE)
    except ValueError as exc:
        console.print(f"[red]参数错误[/red] {exc}")
        raise typer.Exit(EXIT_USAGE)

    _print_checks(result.checks)
    dropped = result.meta.get("dropped_fields") or []
    if dropped:
        console.print(
            f"[yellow]端点不支持这些请求字段，已降级：{'、'.join(dropped)}[/yellow]"
        )
    if result.failed:
        console.print("[red]质量门控未通过，未产出交付物[/red]")
        raise typer.Exit(EXIT_RUN_FAILED)

    console.print(f"[green]交付物[/green] {result.output_path}")
    console.print(
        f"[dim]提示词 {len(result.doc.final_prompt)} 字符｜模型 {result.meta['model']}"
        f"｜思考深度 {result.meta['reasoning_effort'] or 'none'}[/dim]"
    )
    raise typer.Exit(EXIT_OK)


def _print_checks(checks) -> None:
    table = Table(title="质量门控", show_lines=False)
    table.add_column("检查项")
    table.add_column("级别")
    table.add_column("说明")
    for check in checks:
        color = {"fail": "red", "warn": "yellow", "pass": "green"}[check.level]
        table.add_row(check.name, f"[{color}]{check.level}[/{color}]", check.detail)
    console.print(table)


if __name__ == "__main__":
    app()
