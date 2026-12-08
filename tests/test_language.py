"""输出语种判定与提示词注入。"""

from image_prompt_cli.pipeline.assemble import build_system_prompt
from image_prompt_cli.pipeline.language import (
    CHINESE,
    ENGLISH,
    detect_language,
    language_directive,
)


def test_english_input_detects_english():
    assert detect_language("photograph of an asian woman standing outdoors") == ENGLISH


def test_chinese_input_detects_chinese():
    assert detect_language("雨天的城市街头，一位女孩撑着黑伞") == CHINESE


def test_mixed_input_follows_majority_language():
    text = (
        "Cinematic fine-art portrait, half-body framing.\n\n"
        "角色与面部细节 一名年轻亚洲女性，冷白细腻肌肤，五官精致立体，高颧骨，尖下巴，"
        "下颌线紧致清晰；细长眉形，眉心微收。"
    )
    assert detect_language(text) == CHINESE


def test_empty_input_defaults_to_chinese():
    assert detect_language("") == CHINESE


def test_directive_is_written_in_target_language():
    assert "English" in language_directive(ENGLISH)
    assert "中文" in language_directive(CHINESE)


def test_system_prompt_ends_with_language_directive():
    prompt = build_system_prompt("default", ENGLISH)
    assert prompt.split("\n\n---\n\n")[-1].startswith("## Output language")


def test_system_prompt_without_language_has_no_directive():
    prompt = build_system_prompt("default")
    assert "## Output language" not in prompt
