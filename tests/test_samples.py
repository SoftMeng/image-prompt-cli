"""参考样本库读取与随机抽取。"""

from __future__ import annotations

from image_prompt_cli.pipeline.samples import (
    USER_SAMPLE_MIN_CHARS,
    has_user_sample,
    library_samples,
    pick_sample,
)


def test_library_samples_is_non_empty_and_prefixed():
    """样本库非空，且全部以 few-shot-example_ 开头。"""
    samples = library_samples()
    assert samples
    assert all(sample.name.startswith("few-shot-example_") for sample in samples)
    assert all(sample.text.strip() for sample in samples)


def test_pick_sample_is_reproducible_for_same_seed():
    """同一 seed 的抽样结果相同。"""
    assert pick_sample(42).name == pick_sample(42).name
    assert pick_sample(42).text == pick_sample(42).text


def test_pick_sample_returns_a_library_member():
    """抽到的样本来自样本库。"""
    names = {sample.name for sample in library_samples()}
    assert pick_sample(7).name in names


def test_has_user_sample_uses_length_threshold():
    """输入长度达到阈值才算用户贴了参考样本。"""
    assert has_user_sample("短") is False
    assert has_user_sample("长" * (USER_SAMPLE_MIN_CHARS - 1)) is False
    assert has_user_sample("长" * USER_SAMPLE_MIN_CHARS) is True
