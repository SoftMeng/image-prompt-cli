"""PromptDoc 结构契约：段落别名归一、自定义维度名与缺段校验。"""

from __future__ import annotations

import pytest

from image_prompt_cli.models import SECTION_NAMES, PromptDoc

CUSTOM_SECTIONS = [
    {"name": "橘猫", "content": "一只毛色蓬松的橘猫"},
    {"name": "材质与细节", "content": "毛发、木纹与纸页边缘的质感"},
    {"name": "环境", "content": "旧书店靠窗的木质书架"},
    {"name": "构图镜头", "content": "中景，平视，主体居左"},
    {"name": "氛围质感", "content": "午后暖调，浮尘在光柱里浮动"},
]


def build(sections: list[dict[str, str]]) -> PromptDoc:
    """按给定段落构造 PromptDoc。"""
    return PromptDoc.model_validate(
        {
            "title": "标题",
            "thinking": "思考",
            "sections": sections,
            "final_prompt": "最终提示词",
        }
    )


def test_english_aliases_are_canonicalized():
    """英文别名归一到 5 段标准名。"""
    doc = build(
        [
            {"name": "character", "content": "人物内容"},
            {"name": "clothing", "content": "服装内容"},
            {"name": "scene", "content": "环境内容"},
            {"name": "composition", "content": "构图内容"},
            {"name": "mood", "content": "氛围内容"},
        ]
    )
    assert [section.name for section in doc.sections] == list(SECTION_NAMES)
    assert [section.content for section in doc.sections] == [
        "人物内容",
        "服装内容",
        "环境内容",
        "构图内容",
        "氛围内容",
    ]


def test_chinese_aliases_are_canonicalized():
    """中文别名归一到 5 段标准名。"""
    doc = build(
        [
            {"name": "角色", "content": "人物内容"},
            {"name": "服饰", "content": "服装内容"},
            {"name": "场景", "content": "环境内容"},
            {"name": "构图", "content": "构图内容"},
            {"name": "氛围", "content": "氛围内容"},
        ]
    )
    assert [section.name for section in doc.sections] == list(SECTION_NAMES)


def test_aliases_are_case_insensitive():
    """别名大小写不敏感。"""
    doc = build(
        [
            {"name": "Character", "content": "人物内容"},
            {"name": "CLOTHING", "content": "服装内容"},
            {"name": "Scene", "content": "环境内容"},
            {"name": "Composition", "content": "构图内容"},
            {"name": "Mood", "content": "氛围内容"},
        ]
    )
    assert [section.name for section in doc.sections] == list(SECTION_NAMES)


def test_missing_section_raises_validation_error():
    """缺段抛校验错误。"""
    with pytest.raises(ValueError):
        build(
            [
                {"name": "人物", "content": "人物内容"},
                {"name": "服装", "content": "服装内容"},
                {"name": "环境", "content": "环境内容"},
                {"name": "构图镜头", "content": "构图内容"},
            ]
        )


def test_empty_section_content_raises_validation_error():
    """空段抛校验错误。"""
    with pytest.raises(ValueError):
        build(
            [
                {"name": "人物", "content": "人物内容"},
                {"name": "服装", "content": "  "},
                {"name": "环境", "content": "环境内容"},
                {"name": "构图镜头", "content": "构图内容"},
                {"name": "氛围质感", "content": "氛围内容"},
            ]
        )


def test_custom_section_names_are_valid():
    """自定义段落名合法，不再有白名单。"""
    doc = build(CUSTOM_SECTIONS)
    assert [section.name for section in doc.sections] == [
        "橘猫",
        "材质与细节",
        "环境",
        "构图镜头",
        "氛围质感",
    ]


def test_duplicated_section_name_raises_validation_error():
    """归一后重名的段落抛校验错误。"""
    with pytest.raises(ValueError):
        build(
            [
                {"name": "橘猫", "content": "猫"},
                {"name": "橘猫", "content": "另一只猫"},
                {"name": "环境", "content": "环境内容"},
                {"name": "构图镜头", "content": "构图内容"},
                {"name": "氛围质感", "content": "氛围内容"},
            ]
        )


def test_alias_and_canonical_name_clash_raises_validation_error():
    """别名归一后与标准名撞车同样算重复。"""
    with pytest.raises(ValueError):
        build(
            [
                {"name": "橘猫", "content": "猫"},
                {"name": "material", "content": "材质"},
                {"name": "材质与细节", "content": "另一份材质"},
                {"name": "构图镜头", "content": "构图内容"},
                {"name": "氛围质感", "content": "氛围内容"},
            ]
        )


def test_six_sections_raise_validation_error():
    """6 段超出契约，抛校验错误。"""
    with pytest.raises(ValueError):
        build(CUSTOM_SECTIONS + [{"name": "光线", "content": "逆光"}])


def test_four_sections_raise_validation_error():
    """4 段不足契约，抛校验错误。"""
    with pytest.raises(ValueError):
        build(CUSTOM_SECTIONS[:-1])


def test_standard_names_are_reordered_to_canonical_order():
    """5 个标准名乱序给出时按标准顺序重排。"""
    doc = build(
        [
            {"name": "氛围质感", "content": "氛围内容"},
            {"name": "人物", "content": "人物内容"},
            {"name": "构图镜头", "content": "构图内容"},
            {"name": "服装", "content": "服装内容"},
            {"name": "环境", "content": "环境内容"},
        ]
    )
    assert [section.name for section in doc.sections] == list(SECTION_NAMES)
    assert [section.content for section in doc.sections] == [
        "人物内容",
        "服装内容",
        "环境内容",
        "构图内容",
        "氛围内容",
    ]


def test_mixed_names_keep_model_order():
    """混合名不构成标准 5 名时保持模型给的顺序。"""
    doc = build(
        [
            {"name": "橘猫", "content": "猫"},
            {"name": "环境", "content": "环境内容"},
            {"name": "人物", "content": "人物内容"},
            {"name": "构图镜头", "content": "构图内容"},
            {"name": "材质与细节", "content": "材质内容"},
        ]
    )
    assert [section.name for section in doc.sections] == [
        "橘猫",
        "环境",
        "人物",
        "构图镜头",
        "材质与细节",
    ]


def test_english_subject_alias_is_canonicalized():
    """英文别名 subject 归一到「主体」。"""
    doc = build(
        [
            {"name": "character", "content": "人物内容"},
            {"name": "subject", "content": "主体内容"},
            {"name": "clothing", "content": "服装内容"},
            {"name": "composition", "content": "构图内容"},
            {"name": "mood", "content": "氛围内容"},
        ]
    )
    assert [section.name for section in doc.sections] == [
        "人物",
        "主体",
        "服装",
        "构图镜头",
        "氛围质感",
    ]


def test_empty_content_in_custom_section_raises_validation_error():
    """自定义段落内容为空同样抛校验错误。"""
    with pytest.raises(ValueError):
        build(
            [
                {"name": "橘猫", "content": "猫"},
                {"name": "材质与细节", "content": "   "},
                {"name": "环境", "content": "环境内容"},
                {"name": "构图镜头", "content": "构图内容"},
                {"name": "氛围质感", "content": "氛围内容"},
            ]
        )
