"""端到端编排：路由 → 组装 → 调用 → 解析 → 门控 → 渲染 → 落盘。"""

from __future__ import annotations

import re
import random
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path

from image_prompt_cli.llm.client import LLMClient
from image_prompt_cli.models import CheckResult, LLMConfig, PromptDoc, RequestSpec
from image_prompt_cli.modes.registry import MODES
from image_prompt_cli.modes.router import RouteResult, route
from image_prompt_cli.naming import render_filename
from image_prompt_cli.pipeline.assemble import build_system_prompt, build_user_prompt
from image_prompt_cli.pipeline.checks import run_checks
from image_prompt_cli.pipeline.consistency import run_consistency
from image_prompt_cli.pipeline.language import detect_language
from image_prompt_cli.pipeline.parse import parse_json_object
from image_prompt_cli.pipeline.render import render
from image_prompt_cli.pipeline.retrieval import bm25_search
from image_prompt_cli.pipeline.samples import Sample, has_user_sample, library_samples, pick_sample
from image_prompt_cli.workspace import Workspace

OUTPUT_FORMATS: tuple[str, ...] = ("md", "txt", "json")
MAX_IMAGES = 6
MAX_IMAGE_BYTES = 10 * 1024 * 1024
MAX_TOTAL_IMAGE_BYTES = 30 * 1024 * 1024
IMAGE_SUFFIXES: tuple[str, ...] = (".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp")
RAG_TOP_K = 3


class RunError(RuntimeError):
    """运行期参数或数据错误。"""


@dataclass
class Prepared:
    request: RequestSpec
    route: RouteResult
    samples: list[Sample]
    system_prompt: str
    user_prompt: str
    workspace: Workspace
    run_dir: Path
    images: list[Path]
    moment: datetime


@dataclass
class RunResult:
    doc: PromptDoc
    route: RouteResult
    checks: list[CheckResult]
    run_dir: Path
    output_path: Path | None = None
    meta: dict = field(default_factory=dict)

    @property
    def failed(self) -> bool:
        return any(check.failed for check in self.checks)


def prepare(request: RequestSpec) -> Prepared:
    """路由、选样本、组装提示词并落中间产物。"""
    if request.output_format not in OUTPUT_FORMATS:
        raise RunError(
            f"不支持的输出格式：{request.output_format}（可选 {'/'.join(OUTPUT_FORMATS)}）"
        )
    images = _validate_images(request.input_images)
    route_result = route(request.input, request.idea, request.mode, request.seed)
    samples = _select_samples(route_result.mode, request)

    system_prompt = build_system_prompt(route_result.mode, detect_language(request.input))
    user_prompt = build_user_prompt(request.input, request.idea, samples, len(images))

    workspace = Workspace.create(request.workspace)
    moment = datetime.now()
    run_dir = workspace.run_dir(moment.strftime("%Y%m%d%H%M%S"), route_result.mode)

    workspace.write_json(
        run_dir / "request.json",
        {
            "input": request.input,
            "idea": request.idea,
            "input_images": [str(path) for path in images],
            "output_format": request.output_format,
            "output_filename_format": request.output_filename_format,
            "seed": request.seed,
            "reasoning_effort": request.reasoning_effort,
        },
    )
    workspace.write_json(
        run_dir / "mode.json",
        {
            "mode": route_result.mode,
            "label": MODES[route_result.mode].label,
            "source": route_result.source,
            "matched": list(route_result.matched),
            "samples": [sample.name for sample in samples],
            "retrieval": "lexical-bm25" if route_result.mode == "rag" else None,
        },
    )
    workspace.write_text(run_dir / "prompt.md", f"{system_prompt}\n\n---\n\n{user_prompt}")
    for sample in samples:
        workspace.write_text(run_dir / "samples" / f"{sample.name}.txt", sample.text)

    return Prepared(
        request=request,
        route=route_result,
        samples=samples,
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        workspace=workspace,
        run_dir=run_dir,
        images=images,
        moment=moment,
    )


def execute(prepared: Prepared, config: LLMConfig) -> RunResult:
    """调用模型产出文档，落盘交付物。"""
    client = LLMClient(config)
    try:
        if prepared.route.mode == "self-consistency":
            outcome = run_consistency(
                client,
                prepared.system_prompt,
                prepared.user_prompt,
                prepared.images,
                reasoning_effort=prepared.request.reasoning_effort,
            )
            doc, raws = outcome.doc, outcome.raws
        else:
            raws: list[str] = []
            doc = _generate(client, prepared, raws)
    finally:
        client.close()

    prepared.workspace.write_text(
        prepared.run_dir / "response_raw.txt", "\n\n---\n\n".join(raws)
    )
    checks = run_checks(
        doc,
        has_sample=bool(prepared.samples) or has_user_sample(prepared.request.input),
        request_text=prepared.request.input,
    )
    prepared.workspace.write_json(
        prepared.run_dir / "checks.json", [asdict(check) for check in checks]
    )

    meta = {
        "mode": prepared.route.mode,
        "mode_label": MODES[prepared.route.mode].label,
        "model": config.model,
        "reasoning_effort": prepared.request.reasoning_effort,
        "created_at": prepared.moment.isoformat(timespec="seconds"),
        "route": {
            "source": prepared.route.source,
            "matched": list(prepared.route.matched),
        },
        "samples": [sample.name for sample in prepared.samples],
        "dropped_fields": sorted(client.dropped_fields),
        "checks": [asdict(check) for check in checks],
    }
    result = RunResult(doc=doc, route=prepared.route, checks=checks, run_dir=prepared.run_dir, meta=meta)
    if result.failed:
        return result

    filename = render_filename(
        prepared.request.output_filename_format,
        desc=_desc(doc, prepared.request.input),
        mode=prepared.route.mode,
        ext=prepared.request.output_format,
        moment=prepared.moment,
    )
    filename = f"{filename}.{prepared.request.output_format}"
    result.output_path = prepared.workspace.deliver(
        filename, render(doc, prepared.request.output_format, meta)
    )
    return result


def doc_from_response(raw: str) -> PromptDoc:
    """把模型响应解析成文档；结构不合契约时抛错。"""
    return PromptDoc.model_validate(parse_json_object(raw))


def _generate(client: LLMClient, prepared: Prepared, raws: list[str]) -> PromptDoc:
    effort = prepared.request.reasoning_effort
    raw = client.chat(prepared.system_prompt, prepared.user_prompt, prepared.images, reasoning_effort=effort)
    raws.append(raw)
    try:
        return doc_from_response(raw)
    except ValueError as exc:
        correction = (
            prepared.user_prompt
            + f"\n\n上一次输出未通过格式校验（{exc}）。"
            "请严格按基础包的 JSON 契约重新输出，不要输出任何解释文字。"
        )
        raw_retry = client.chat(
            prepared.system_prompt, correction, prepared.images, reasoning_effort=effort
        )
        raws.append(raw_retry)
        return doc_from_response(raw_retry)


def _select_samples(mode: str, request: RequestSpec) -> list[Sample]:
    if mode == "multi-shot":
        return [pick_sample(request.seed)]
    if mode == "few-shot":
        if has_user_sample(request.input):
            return []
        return [pick_sample(request.seed)]
    if mode == "rag":
        library = library_samples()
        query = f"{request.input}\n{request.idea}"
        hits = bm25_search(query, [(sample.name, sample.text) for sample in library], RAG_TOP_K)
        picked = {key for key, _ in hits}
        selected = [sample for sample in library if sample.name in picked]
        if selected:
            return selected
        # 样本库是英文，中文诉求检索不到相似样本时退回随机抽样
        return random.Random(request.seed).sample(library, min(RAG_TOP_K, len(library)))
    return []


def _validate_images(paths: list[Path]) -> list[Path]:
    if len(paths) > MAX_IMAGES:
        raise RunError(f"参考图最多 {MAX_IMAGES} 张，收到 {len(paths)} 张")
    resolved: list[Path] = []
    total = 0
    for index, path in enumerate(paths, 1):
        if not path.exists():
            raise RunError(f"参考图 {index} 不存在：{path}")
        if not path.is_file():
            raise RunError(f"参考图 {index} 不是文件：{path}")
        if path.suffix.lower() not in IMAGE_SUFFIXES:
            raise RunError(
                f"参考图 {index} 不是支持的图片格式（{'/'.join(IMAGE_SUFFIXES)}）：{path}"
            )
        size = path.stat().st_size
        if size > MAX_IMAGE_BYTES:
            raise RunError(f"参考图 {index} 超过 {MAX_IMAGE_BYTES // 1024 // 1024}MB：{path}")
        total += size
        resolved.append(path.resolve())
    if total > MAX_TOTAL_IMAGE_BYTES:
        raise RunError(f"参考图总大小超过 {MAX_TOTAL_IMAGE_BYTES // 1024 // 1024}MB")
    return resolved


def _desc(doc: PromptDoc, input_text: str) -> str:
    title = doc.title.strip()
    if title:
        return title
    cleaned = re.sub(r"\s+", " ", input_text).strip()
    return cleaned[:20] or "未命名"
