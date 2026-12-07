"""数据模型：请求、配置、产出文档、检查结果。"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from pydantic import BaseModel, model_validator

SECTION_NAMES: tuple[str, ...] = ("人物", "服装", "环境", "构图镜头", "氛围质感")
ELEMENT_COUNT = 5

_SECTION_ALIASES: dict[str, str] = {
    "人物": "人物",
    "角色": "人物",
    "character": "人物",
    "person": "人物",
    "subject": "主体",
    "主体": "主体",
    "服装": "服装",
    "服饰": "服装",
    "clothing": "服装",
    "outfit": "服装",
    "wardrobe": "服装",
    "材质与细节": "材质与细节",
    "材质细节": "材质与细节",
    "material": "材质与细节",
    "materials": "材质与细节",
    "环境": "环境",
    "场景": "环境",
    "environment": "环境",
    "background": "环境",
    "scene": "环境",
    "场景层次": "场景层次",
    "scene layers": "场景层次",
    "构图镜头": "构图镜头",
    "构图": "构图镜头",
    "镜头": "构图镜头",
    "composition": "构图镜头",
    "camera": "构图镜头",
    "氛围质感": "氛围质感",
    "氛围": "氛围质感",
    "质感": "氛围质感",
    "atmosphere": "氛围质感",
    "texture": "氛围质感",
    "mood": "氛围质感",
}


class Section(BaseModel):
    name: str
    content: str


class PromptDoc(BaseModel):
    """一次产出的完整文档：标题 + 思考过程 + 5 段视觉要素 + 最终提示词。

    段落名按主体类型自适应（人像=人物/服装/环境/构图镜头/氛围质感，
    静物=主体/材质与细节/环境/构图镜头/氛围质感，以此类推），
    契约只约束数量、名称唯一与内容非空。
    """

    title: str
    thinking: str
    sections: list[Section]
    final_prompt: str

    @model_validator(mode="after")
    def _canonicalize_sections(self) -> "PromptDoc":
        buckets: dict[str, str] = {}
        for section in self.sections:
            raw_name = section.name.strip()
            if not raw_name:
                raise ValueError("段落名不能为空")
            name = _SECTION_ALIASES.get(raw_name.lower(), raw_name)
            if name in buckets:
                raise ValueError(f"段落重复：{name}")
            if not section.content.strip():
                raise ValueError(f"段落内容为空：{name}")
            buckets[name] = section.content
        if len(buckets) != ELEMENT_COUNT:
            raise ValueError(f"视觉要素应为 {ELEMENT_COUNT} 段，实际 {len(buckets)} 段")
        if set(buckets) == set(SECTION_NAMES):
            self.sections = [Section(name=name, content=buckets[name]) for name in SECTION_NAMES]
        else:
            self.sections = [Section(name=name, content=buckets[name]) for name in buckets]
        return self


@dataclass(frozen=True)
class LLMConfig:
    base_url: str
    api_key: str
    model: str
    source: str = ""


@dataclass
class RequestSpec:
    workspace: Path
    input: str
    input_images: list[Path] = field(default_factory=list)
    output_format: str = "md"
    output_filename_format: str = "${yyyyMMddHHmmss}-${desc}"
    idea: str = ""
    mode: str = ""
    seed: int | None = None
    reasoning_effort: str | None = "low"


@dataclass
class CheckResult:
    name: str
    level: str
    detail: str = ""

    @property
    def failed(self) -> bool:
        return self.level == "fail"

    @property
    def warned(self) -> bool:
        return self.level == "warn"
