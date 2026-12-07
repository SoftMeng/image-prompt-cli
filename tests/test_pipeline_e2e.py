"""离线端到端：prepare → execute → 交付物与中间产物落盘。"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from image_prompt_cli.models import RequestSpec
from image_prompt_cli.pipeline.run import RunError, execute, prepare

PATH_MARKERS = {
    "A": "不受常规约束，追求视觉惊喜与突破",
    "B": "3 秒抓眼、爆款逻辑、强传播力、辨识度高",
    "C": "靠可见的摄影手段而非摄影家人名建立专业感",
}

RUN_ARTIFACTS = ("request.json", "mode.json", "prompt.md", "response_raw.txt", "checks.json")

STILL_LIFE_SECTIONS = [
    {"name": "橘猫", "content": "一只毛色蓬松的橘猫，前爪搭在窗台边"},
    {"name": "材质与细节", "content": "毛发、木纹与纸页边缘的质感"},
    {"name": "环境", "content": "旧书店靠窗的木质书架与堆叠旧书"},
    {"name": "构图镜头", "content": "中景，平视，主体居左，背景虚化"},
    {"name": "氛围质感", "content": "午后暖调，浮尘在光柱里浮动"},
]

STILL_LIFE_PROMPT = (
    "一只橘猫趴在旧书店的窗台上，午后斜光穿过木格窗棂落在蓬松的橘色毛发上，"
    "背景是堆叠的旧书与一盏暖色台灯，中景平视构图，浅景深，低饱和暖调，画面安静。"
)


def path_of(call: dict) -> str | None:
    """从请求体的 system 消息尾段认出这是哪条创作路径。"""
    system = call["body"]["messages"][0]["content"]
    tail = system.split("## 本次创作路径")[-1]
    for name, marker in PATH_MARKERS.items():
        if marker in tail:
            return name
    return None


def read_checks(run_dir: Path) -> list[dict]:
    """读取落盘的 checks.json。"""
    return json.loads((run_dir / "checks.json").read_text(encoding="utf-8"))


def test_prepare_writes_request_mode_and_prompt(tmp_path):
    """prepare 落盘 request.json、mode.json、prompt.md。"""
    prepared = prepare(RequestSpec(workspace=tmp_path, input="一位女性站在黄昏街道上"))
    assert prepared.run_dir.parent.name == "runs"
    assert prepared.run_dir.name.endswith("-default")
    for name in ("request.json", "mode.json", "prompt.md"):
        assert (prepared.run_dir / name).exists()


def test_prepare_rejects_unknown_output_format(tmp_path):
    """非法输出格式在 prepare 阶段就抛 RunError。"""
    with pytest.raises(RunError):
        prepare(RequestSpec(workspace=tmp_path, input="一位女性", output_format="pdf"))


def test_prepare_rejects_missing_reference_image(tmp_path):
    """参考图不存在时抛 RunError。"""
    with pytest.raises(RunError):
        prepare(
            RequestSpec(
                workspace=tmp_path,
                input="一位女性",
                input_images=[tmp_path / "nope.png"],
            )
        )


def test_prepare_dumps_sample_text_for_multi_shot(tmp_path):
    """multi-shot 模式把抽中的样本原文写进 samples/。"""
    prepared = prepare(
        RequestSpec(workspace=tmp_path, input="从库里抽一个样本", mode="multi-shot", seed=3)
    )
    assert prepared.route.mode == "multi-shot"
    assert len(prepared.samples) == 1
    sample_file = prepared.run_dir / "samples" / f"{prepared.samples[0].name}.txt"
    assert sample_file.exists()


def test_execute_writes_deliverable_and_run_artifacts(tmp_path, llm_stub, make_doc_payload, dumps, fake_config):
    """交付物落到工作空间根目录，中间产物齐备。"""
    llm_stub.queue(dumps(make_doc_payload()))
    prepared = prepare(RequestSpec(workspace=tmp_path, input="一位女性站在黄昏街道上"))
    result = execute(prepared, fake_config)

    assert result.failed is False
    assert result.output_path is not None
    assert result.output_path.exists()
    assert result.output_path.parent == prepared.workspace.root
    assert result.output_path.suffix == ".md"
    assert re.fullmatch(r"\d{14}-.+\.md", result.output_path.name)
    assert result.output_path.name.startswith(prepared.moment.strftime("%Y%m%d%H%M%S"))

    for name in RUN_ARTIFACTS:
        assert (prepared.run_dir / name).exists()


def test_run_artifacts_capture_request_mode_and_prompts(
    tmp_path, llm_stub, make_doc_payload, dumps, fake_config
):
    """request.json / mode.json / prompt.md 的内容与本次请求一致。"""
    llm_stub.queue(dumps(make_doc_payload()))
    prepared = prepare(
        RequestSpec(
            workspace=tmp_path,
            input="一位女性站在黄昏街道上",
            idea="暖色调",
            output_format="md",
            seed=11,
        )
    )
    execute(prepared, fake_config)

    request = json.loads((prepared.run_dir / "request.json").read_text(encoding="utf-8"))
    assert request["input"] == "一位女性站在黄昏街道上"
    assert request["idea"] == "暖色调"
    assert request["output_format"] == "md"
    assert request["seed"] == 11

    mode = json.loads((prepared.run_dir / "mode.json").read_text(encoding="utf-8"))
    assert mode["mode"] == prepared.route.mode
    assert mode["source"] == prepared.route.source

    prompt = (prepared.run_dir / "prompt.md").read_text(encoding="utf-8")
    assert prepared.system_prompt in prompt
    assert prepared.user_prompt in prompt


def test_execute_sends_openai_compatible_request(tmp_path, llm_stub, make_doc_payload, dumps, fake_config):
    """请求体带模型名与 JSON 模式，鉴权头与端点符合 OpenAI 兼容约定。"""
    llm_stub.queue(dumps(make_doc_payload()))
    prepared = prepare(RequestSpec(workspace=tmp_path, input="一位女性站在黄昏街道上"))
    execute(prepared, fake_config)

    call = llm_stub.calls[0]
    assert call["url"].endswith("/chat/completions")
    assert call["headers"]["Authorization"] == "Bearer fake-key"
    assert call["body"]["model"] == "fake-model"
    assert call["body"]["response_format"] == {"type": "json_object"}
    assert call["body"]["messages"][0]["role"] == "system"
    assert call["body"]["messages"][1]["role"] == "user"


def test_execute_delivered_markdown_has_full_skeleton(tmp_path, llm_stub, make_doc_payload, dumps, fake_config):
    """md 交付物含 5 段式骨架与围栏。"""
    llm_stub.queue(dumps(make_doc_payload()))
    prepared = prepare(RequestSpec(workspace=tmp_path, input="一位女性站在黄昏街道上"))
    result = execute(prepared, fake_config)

    text = result.output_path.read_text(encoding="utf-8")
    assert "# 黄昏街角" in text
    assert "### 1. 人物" in text
    assert "## 三、最终完整提示词" in text
    assert "```" in text


@pytest.mark.parametrize("output_format", ["md", "txt", "json"])
def test_execute_supports_every_output_format(
    tmp_path, llm_stub, make_doc_payload, dumps, fake_config, output_format
):
    """md / txt / json 三种格式都能产出交付物。"""
    llm_stub.queue(dumps(make_doc_payload()))
    prepared = prepare(
        RequestSpec(workspace=tmp_path, input="一位女性站在黄昏街道上", output_format=output_format)
    )
    result = execute(prepared, fake_config)

    assert result.output_path.exists()
    assert result.output_path.suffix == f".{output_format}"
    content = result.output_path.read_text(encoding="utf-8")
    if output_format == "json":
        payload = json.loads(content)
        assert payload["title"] == "黄昏街角"
        assert len(payload["sections"]) == 5
        assert payload["meta"]["mode"] == "default"
    elif output_format == "txt":
        assert content.strip() == result.doc.final_prompt.strip()


def test_execute_warns_on_blacklist_but_still_delivers(
    tmp_path, llm_stub, make_doc_payload, dumps, fake_config
):
    """黑名单词只告警，交付物照常落盘。"""
    payload = make_doc_payload(
        final_prompt="一位女性站在窗边，脸上有明显的腮红，背景是灰白墙面。"
    )
    llm_stub.queue(dumps(payload))
    prepared = prepare(RequestSpec(workspace=tmp_path, input="一位女性站在窗边"))
    result = execute(prepared, fake_config)

    assert result.failed is False
    assert result.output_path is not None
    assert result.output_path.exists()

    checks = read_checks(prepared.run_dir)
    face = next(item for item in checks if item["name"] == "腮红/面中黑名单")
    assert face["level"] == "warn"


def test_execute_fails_and_blocks_delivery_on_empty_final_prompt(
    tmp_path, llm_stub, make_doc_payload, dumps, fake_config
):
    """final_prompt 为空判 fail，不产出交付物。"""
    llm_stub.queue(dumps(make_doc_payload(final_prompt="")))
    prepared = prepare(RequestSpec(workspace=tmp_path, input="一位女性站在窗边"))
    result = execute(prepared, fake_config)

    assert result.failed is True
    assert result.output_path is None
    assert list(prepared.workspace.root.glob("*.md")) == []

    checks = read_checks(prepared.run_dir)
    non_empty = next(item for item in checks if item["name"] == "最终提示词非空")
    assert non_empty["level"] == "fail"


def test_execute_retries_once_on_contract_violation(
    tmp_path, llm_stub, make_doc_payload, dumps, fake_config
):
    """结构不合契约时带纠正提示重试 1 次后成功。"""
    llm_stub.queue("这不是 JSON", dumps(make_doc_payload()))
    prepared = prepare(RequestSpec(workspace=tmp_path, input="一位女性站在黄昏街道上"))
    result = execute(prepared, fake_config)

    assert llm_stub.call_count == 2
    assert result.failed is False
    assert result.output_path.exists()
    assert "上一次输出未通过格式校验" in llm_stub.calls[1]["body"]["messages"][1]["content"]


def test_execute_self_consistency_picks_winner_in_range(
    tmp_path, llm_stub, make_doc_payload, dumps, fake_config
):
    """自洽模式跑 3 条路径 + 1 次裁决，选出的 winner 落在 1..3。"""
    titles = ["路径1", "路径2", "路径3"]
    llm_stub.queue(
        *[
            dumps(
                make_doc_payload(
                    title=title,
                    final_prompt=f"候选{index}的最终提示词，人物站在黄昏街道上，暖光从左侧照入。",
                )
            )
            for index, title in enumerate(titles, 1)
        ],
        dumps({"winner": 2, "reason": "构图更抓眼"}),
    )
    prepared = prepare(
        RequestSpec(workspace=tmp_path, input="自由创作一张黄昏人像", mode="self-consistency")
    )
    result = execute(prepared, fake_config)

    assert prepared.route.mode == "self-consistency"
    assert llm_stub.call_count == 4

    path_calls = {path_of(call): call["index"] for call in llm_stub.calls[:3]}
    assert set(path_calls) == {"A", "B", "C"}
    expected_title = titles[path_calls["B"]]

    assert result.doc.title == expected_title
    assert result.doc.title in titles
    assert "三路径评估：构图更抓眼" in result.doc.thinking
    assert result.output_path.exists()
    assert len(read_checks(prepared.run_dir)) > 0


def test_execute_self_consistency_records_all_raws(tmp_path, llm_stub, make_doc_payload, dumps, fake_config):
    """自洽模式的 response_raw.txt 含 3 条路径与 1 条裁决。"""
    llm_stub.queue(
        *[
            dumps(make_doc_payload(title=f"路径{index}", final_prompt=f"候选{index}的提示词。"))
            for index in (1, 2, 3)
        ],
        dumps({"winner": 1, "reason": "路径A最完整"}),
    )
    prepared = prepare(
        RequestSpec(workspace=tmp_path, input="自由创作一张黄昏人像", mode="self-consistency")
    )
    execute(prepared, fake_config)

    raw = (prepared.run_dir / "response_raw.txt").read_text(encoding="utf-8")
    assert len(raw.split("\n\n---\n\n")) == 4


def test_execute_delivers_custom_dimensions_for_non_portrait_request(
    tmp_path, llm_stub, make_doc_payload, dumps, fake_config
):
    """非人像诉求配自定义维度名时，交付物落盘且门控全 pass。"""
    llm_stub.queue(
        dumps(
            make_doc_payload(
                title="书店窗台的橘猫",
                final_prompt=STILL_LIFE_PROMPT,
                sections=STILL_LIFE_SECTIONS,
            )
        )
    )
    prepared = prepare(RequestSpec(workspace=tmp_path, input="一只橘猫趴在旧书店的窗台上"))
    result = execute(prepared, fake_config)

    assert result.failed is False
    assert result.output_path is not None
    assert result.output_path.exists()

    text = result.output_path.read_text(encoding="utf-8")
    assert "## 二、视觉要素清单" in text
    assert "### 1. 橘猫" in text
    assert "### 2. 材质与细节" in text
    assert "### 5. 氛围质感" in text

    assert all(item["level"] == "pass" for item in read_checks(prepared.run_dir))
