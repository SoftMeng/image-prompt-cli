"""回归测试：修复过的缺陷各自锁一条。"""

from __future__ import annotations

import json

import pytest

from image_prompt_cli.config import parse_env_file, resolve_config
from image_prompt_cli.models import PromptDoc
from image_prompt_cli.pipeline.checks import run_checks
from image_prompt_cli.pipeline.samples import has_user_sample
from image_prompt_cli.workspace import Workspace


def test_env_file_candidates_merge_instead_of_first_wins(tmp_path, monkeypatch):
    """exe 同目录的 .env 少一个变量时，应由当前目录的 .env 补齐。"""
    exe_dir = tmp_path / "bin"
    work_dir = tmp_path / "work"
    exe_dir.mkdir()
    work_dir.mkdir()
    (exe_dir / ".env").write_text(
        "MY_OPENAI_PROXY_URL=https://a.example/v1\nMY_OPENAI_API_KEY=sk-a\n", encoding="utf-8"
    )
    (work_dir / ".env").write_text("MY_OPENAI_MODEL_NAME=m-x\n", encoding="utf-8")
    monkeypatch.chdir(work_dir)
    monkeypatch.setattr("sys.argv", [str(exe_dir / "image-prompt")])

    config = resolve_config(environ={})

    assert config.base_url == "https://a.example/v1"
    assert config.model == "m-x"


def test_env_file_trailing_comment_is_stripped():
    """未加引号的值后面的行尾注释不应混进值里。"""
    values = parse_env_file("MY_OPENAI_API_KEY=sk-abc123  # 生产环境密钥\n")

    assert values["MY_OPENAI_API_KEY"] == "sk-abc123"


def test_quoted_hash_in_value_is_kept():
    values = parse_env_file('MY_OPENAI_API_KEY="sk-abc # 123"\n')

    assert values["MY_OPENAI_API_KEY"] == "sk-abc # 123"


def test_deliver_does_not_overwrite_existing_file(tmp_path):
    """同名交付物第二次写入要加序号，不能静默覆盖。"""
    workspace = Workspace.create(tmp_path)

    first = workspace.deliver("20260101120000-黄昏街角.md", "第一次")
    second = workspace.deliver("20260101120000-黄昏街角.md", "第二次")

    assert first.read_text(encoding="utf-8") == "第一次"
    assert second.read_text(encoding="utf-8") == "第二次"
    assert second.name == "20260101120000-黄昏街角-2.md"


def test_duplicate_section_is_rejected():
    payload = {
        "title": "t",
        "thinking": "x",
        "sections": [
            {"name": "人物", "content": "a"},
            {"name": "character", "content": "b"},
        ],
        "final_prompt": "p",
    }

    with pytest.raises(ValueError):
        PromptDoc.model_validate(payload)


def test_technique_blacklist_catches_compact_iso():
    doc = PromptDoc.model_validate(
        {
            "title": "t",
            "thinking": "x",
            "sections": [
                {"name": name, "content": "a"} for name in ("人物", "服装", "环境", "构图镜头", "氛围质感")
            ],
            "final_prompt": "画面干净，ISO400 的清晰质感",
        }
    )

    results = {check.name: check for check in run_checks(doc, has_sample=False)}

    assert results["摄影技法词"].level == "warn"
    assert "ISO400" in results["摄影技法词"].detail


def test_portrait_dimension_match_is_case_insensitive():
    """小写 portrait 也要被判成人物维度，不能漏检。"""
    doc = PromptDoc.model_validate(
        {
            "title": "t",
            "thinking": "x",
            "sections": [
                {"name": name, "content": "a"}
                for name in ("portrait", "环境", "构图镜头", "氛围质感", "橘猫")
            ],
            "final_prompt": "一只橘猫趴在窗台上",
        }
    )

    results = {check.name: check for check in run_checks(doc, has_sample=False, request_text="一只橘猫趴在窗台上")}

    assert results["维度与题材匹配"].level == "warn"


def test_request_json_records_reasoning_effort(tmp_path):
    """中间产物要能还原当次的思考深度。"""
    from image_prompt_cli.models import RequestSpec
    from image_prompt_cli.pipeline.run import prepare

    prepared = prepare(
        RequestSpec(
            workspace=tmp_path,
            input="一只橘猫趴在窗台上",
            reasoning_effort="high",
        )
    )

    payload = json.loads((prepared.run_dir / "request.json").read_text(encoding="utf-8"))
    assert payload["reasoning_effort"] == "high"


def test_judge_call_uses_same_reasoning_effort(http_script, fake_config, tmp_path):
    """自洽模式的裁决请求与生成请求用同一个思考深度。"""
    from image_prompt_cli.models import RequestSpec
    from image_prompt_cli.pipeline.run import execute, prepare

    doc = {
        "title": "t",
        "thinking": "x",
        "sections": [
            {"name": name, "content": "a"}
            for name in ("人物", "服装", "环境", "构图镜头", "氛围质感")
        ],
        "final_prompt": "一段提示词",
    }
    http_script.queue(*[http_script.ok(json.dumps(doc, ensure_ascii=False)) for _ in range(4)])
    prepared = prepare(
        RequestSpec(
            workspace=tmp_path,
            input="一位女性侧身站着",
            mode="self-consistency",
            reasoning_effort="max",
        )
    )

    execute(prepared, fake_config)

    efforts = {call["body"].get("reasoning_effort") for call in http_script.calls}
    assert efforts == {"max"}


def test_person_intent_covers_profession_words():
    """职业词（鞋匠/冲浪者）算人像意图，不该误报题材匹配。"""
    doc = PromptDoc.model_validate(
        {
            "title": "t",
            "thinking": "x",
            "sections": [
                {"name": "人物", "content": "a"},
                {"name": "服装", "content": "a"},
                {"name": "环境", "content": "a"},
                {"name": "构图镜头", "content": "a"},
                {"name": "氛围质感", "content": "a"},
            ],
            "final_prompt": "一位老鞋匠低头修鞋",
        }
    )

    results = {check.name: check for check in run_checks(doc, has_sample=False, request_text="一位老鞋匠在工作台前修一只旧皮鞋")}

    assert "维度与题材匹配" not in results or results["维度与题材匹配"].level == "pass"


def test_lamp_halation_is_not_camera_aperture():
    """「灯罩投下暖黄色光圈」是视觉描述，不是摄影技法词。"""
    doc = PromptDoc.model_validate(
        {
            "title": "t",
            "thinking": "x",
            "sections": [
                {"name": name, "content": "a"} for name in ("人物", "服装", "环境", "构图镜头", "氛围质感")
            ],
            "final_prompt": "灯罩下方投下暖黄色光圈，照亮摊开的旧书",
        }
    )

    results = {check.name: check for check in run_checks(doc, has_sample=False)}

    assert results["摄影技法词"].level == "pass"
    assert results["摄影技法词·光圈参数"].level == "pass"


def test_camera_aperture_still_warns():
    doc = PromptDoc.model_validate(
        {
            "title": "t",
            "thinking": "x",
            "sections": [
                {"name": name, "content": "a"} for name in ("人物", "服装", "环境", "构图镜头", "氛围质感")
            ],
            "final_prompt": "大光圈虚化背景",
        }
    )

    results = {check.name: check for check in run_checks(doc, has_sample=False)}

    assert results["摄影技法词·光圈参数"].level == "warn"


def test_user_pasted_sample_counts_as_sample(tmp_path):
    """用户在 input 里贴了样本时，多段骨架不应被判硬换行告警。"""
    from image_prompt_cli.models import RequestSpec
    from image_prompt_cli.pipeline.run import prepare

    long_sample = "按这个风格：" + "This is a photograph of a ferry terminal at dusk. " * 5
    prepared = prepare(RequestSpec(workspace=tmp_path, input=long_sample, mode="few-shot"))

    assert prepared.samples == []
    assert has_user_sample(prepared.request.input)


def test_dimension_label_leak_warns():
    """段名标签被照搬进 final_prompt 要告警。"""
    doc = PromptDoc.model_validate(
        {
            "title": "t",
            "thinking": "x",
            "sections": [
                {"name": name, "content": "a"} for name in ("场景层次", "光线与时间", "画面元素", "构图镜头", "氛围质感")
            ],
            "final_prompt": "场景层次：一条银杏大道向远处延伸，光线与时间：深秋午后",
        }
    )

    results = {check.name: check for check in run_checks(doc, has_sample=False)}

    assert results["段名标签泄漏"].level == "warn"
    assert "场景层次" in results["段名标签泄漏"].detail


def test_prose_with_colon_not_from_dimensions_passes():
    """正文里的普通冒号句不触发段名标签告警。"""
    doc = PromptDoc.model_validate(
        {
            "title": "t",
            "thinking": "x",
            "sections": [
                {"name": name, "content": "a"} for name in ("人物", "服装", "环境", "构图镜头", "氛围质感")
            ],
            "final_prompt": "她记住这句话：安静地走，别回头",
        }
    )

    results = {check.name: check for check in run_checks(doc, has_sample=False)}

    assert results["段名标签泄漏"].level == "pass"


def test_quota_exhaustion_429_raises_unavailable_without_retry(http_script, fake_config):
    """额度耗尽（429 + 2056/用量上限）立即报不可用，不做无意义重试。"""
    from image_prompt_cli.llm.client import LLMClient, LLMUnavailable

    http_script.queue(
        http_script.error(429, "已达到 Token Plan 用量上限：请升级 Token Plan 套餐或购买积分补充用量。 (2056)")
    )
    client = LLMClient(fake_config)
    try:
        with pytest.raises(LLMUnavailable):
            client.chat("系统", "用户")
    finally:
        client.close()

    assert http_script.call_count == 1
