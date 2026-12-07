"""产物渲染：md 骨架、txt 正文、json 全量。"""

from __future__ import annotations

import json

import pytest

from image_prompt_cli.models import SECTION_NAMES
from image_prompt_cli.pipeline.render import render, render_json, render_markdown, render_text


def test_render_markdown_contains_full_skeleton(make_doc):
    """md 含标题、思考过程、视觉要素清单与围栏包裹的最终提示词。"""
    doc = make_doc()
    text = render_markdown(doc)
    assert "# 黄昏街角" in text
    assert "## 一、思考过程" in text
    assert "## 二、视觉要素清单" in text
    assert "### 1. 人物" in text
    assert "### 5. 氛围质感" in text
    assert "## 三、最终完整提示词" in text
    assert "```" in text


def test_render_markdown_lists_custom_section_names(make_doc):
    """md 的小节标题跟着自定义段落名走。"""
    doc = make_doc(
        sections=[
            {"name": "橘猫", "content": "一只毛色蓬松的橘猫"},
            {"name": "材质与细节", "content": "毛发与木纹质感"},
            {"name": "环境", "content": "旧书店靠窗的书架"},
            {"name": "构图镜头", "content": "中景，平视"},
            {"name": "氛围质感", "content": "午后暖调"},
        ]
    )
    text = render_markdown(doc)
    assert "## 二、视觉要素清单" in text
    assert "### 1. 橘猫" in text
    assert "### 2. 材质与细节" in text
    assert "### 5. 氛围质感" in text
    assert "5 段式" not in text


def test_render_markdown_lists_sections_in_canonical_order(make_doc):
    """md 里的 5 段顺序与标准段名一致。"""
    text = render_markdown(make_doc())
    positions = [text.index(f"### {index}. {name}") for index, name in enumerate(SECTION_NAMES, 1)]
    assert positions == sorted(positions)


def test_render_text_contains_only_final_prompt(make_doc):
    """txt 只含最终提示词正文，无围栏无标题。"""
    doc = make_doc()
    text = render_text(doc)
    assert text.strip() == doc.final_prompt.strip()
    assert "#" not in text
    assert "```" not in text


def test_render_text_and_json_carry_custom_section_names(make_doc):
    """txt/json 不因段落名变化而变形。"""
    doc = make_doc(
        sections=[
            {"name": "橘猫", "content": "一只毛色蓬松的橘猫"},
            {"name": "材质与细节", "content": "毛发与木纹质感"},
            {"name": "环境", "content": "旧书店靠窗的书架"},
            {"name": "构图镜头", "content": "中景，平视"},
            {"name": "氛围质感", "content": "午后暖调"},
        ]
    )
    names = ["橘猫", "材质与细节", "环境", "构图镜头", "氛围质感"]

    assert render_text(doc).strip() == doc.final_prompt.strip()

    payload = json.loads(render_json(doc, {"mode": "default"}))
    assert [section["name"] for section in payload["sections"]] == names


def test_render_json_is_parseable_and_carries_sections_and_meta(make_doc):
    """json 可被 json.loads 解析，且含 sections 与 meta。"""
    doc = make_doc()
    meta = {"mode": "default", "model": "fake-model"}
    payload = json.loads(render_json(doc, meta))
    assert payload["title"] == doc.title
    assert payload["thinking"] == doc.thinking
    assert payload["final_prompt"] == doc.final_prompt
    assert [section["name"] for section in payload["sections"]] == list(SECTION_NAMES)
    assert payload["meta"] == meta


@pytest.mark.parametrize("output_format", ["md", "txt", "json"])
def test_render_dispatches_by_output_format(make_doc, output_format):
    """render 按 output_format 分派到对应渲染器。"""
    doc = make_doc()
    meta = {"mode": "default"}
    text = render(doc, output_format, meta)
    assert text
    if output_format == "json":
        assert json.loads(text)["title"] == doc.title
    elif output_format == "txt":
        assert text.strip() == doc.final_prompt.strip()
    else:
        assert text.startswith("# ")


def test_render_rejects_unknown_output_format(make_doc):
    """未知输出格式抛 ValueError。"""
    with pytest.raises(ValueError):
        render(make_doc(), "pdf", {})
