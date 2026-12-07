"""产物渲染：md 走 5 段式骨架，txt 只给提示词，json 给全量结构。"""

from __future__ import annotations

import json
from typing import Any

from image_prompt_cli.models import PromptDoc


def render_markdown(doc: PromptDoc) -> str:
    lines = [
        f"# {doc.title.strip()}",
        "",
        "## 一、思考过程",
        "",
        doc.thinking.strip(),
        "",
        "## 二、视觉要素清单",
        "",
    ]
    for index, section in enumerate(doc.sections, 1):
        lines += [f"### {index}. {section.name}", "", section.content.strip(), ""]
    lines += ["## 三、最终完整提示词", "", "```", doc.final_prompt.strip(), "```", ""]
    return "\n".join(lines)


def render_text(doc: PromptDoc) -> str:
    return doc.final_prompt.strip() + "\n"


def render_json(doc: PromptDoc, meta: dict[str, Any]) -> str:
    payload = {
        "title": doc.title,
        "thinking": doc.thinking,
        "sections": [{"name": section.name, "content": section.content} for section in doc.sections],
        "final_prompt": doc.final_prompt,
        "meta": meta,
    }
    return json.dumps(payload, ensure_ascii=False, indent=2)


def render(doc: PromptDoc, output_format: str, meta: dict[str, Any]) -> str:
    if output_format == "md":
        return render_markdown(doc)
    if output_format == "txt":
        return render_text(doc)
    if output_format == "json":
        return render_json(doc, meta)
    raise ValueError(f"未知输出格式：{output_format}")
