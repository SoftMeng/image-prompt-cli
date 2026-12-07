"""模式路由：关键词优先级、强制模式与自由模式随机分支。"""

from __future__ import annotations

import pytest

from image_prompt_cli.modes.registry import PRIORITY
from image_prompt_cli.modes.router import route


def test_multi_shot_wins_over_few_shot():
    """multi-shot 关键词优先于 few-shot。"""
    result = route("用 multi-shot 模式，参考这段 few-shot 提示词")
    assert result.mode == "multi-shot"


def test_few_shot_wins_over_xiezhen():
    """few-shot 关键词优先于 xiezhen。"""
    result = route("按这个风格写一段 few-shot 的人像")
    assert result.mode == "few-shot"


def test_xiezhen_wins_over_rag():
    """xiezhen 关键词优先于 rag。"""
    result = route("做一张人像写真，用 rag 找相似样本")
    assert result.mode == "xiezhen"


def test_rag_wins_over_self_consistency():
    """rag 关键词优先于 self-consistency。"""
    result = route("用 rag 检索样本，并给出多个候选")
    assert result.mode == "rag"


def test_self_consistency_wins_over_default():
    """只命中 self-consistency 关键词时落到该模式。"""
    result = route("来点发散，多路径对比")
    assert result.mode == "self-consistency"


def test_falls_back_to_default_when_nothing_matches():
    """都不命中时兜底到 default。"""
    result = route("一只猫坐在窗台上")
    assert result.mode == "default"
    assert result.source == "兜底"
    assert result.matched == ()


def test_forced_mode_is_returned_directly():
    """forced 指定模式时直接返回该模式。"""
    result = route("随便写点人像", forced="rag")
    assert result.mode == "rag"
    assert result.source == "指定模式"


def test_forced_unknown_mode_raises_value_error():
    """forced 传未知模式抛 ValueError。"""
    with pytest.raises(ValueError):
        route("随便写点人像", forced="no-such-mode")


def test_free_mode_picks_randomly_but_reproducibly():
    """自由模式走随机分支，同 seed 结果可复现。"""
    first = route("自由模式创作", seed=7)
    second = route("自由模式创作", seed=7)
    assert first.mode == second.mode
    assert first.source == "自由模式随机"
    assert first.mode in PRIORITY


def test_free_mode_takes_precedence_over_keywords():
    """自由模式分支先于关键词命中。"""
    result = route("自由模式，来点 multi-shot 的多样性", seed=1)
    assert result.source == "自由模式随机"


def test_idea_containing_diversity_routes_to_self_consistency():
    """idea 里含"多样性"命中 self-consistency。"""
    result = route("生成一张图", idea="希望有更多多样性")
    assert result.mode == "self-consistency"
    assert "多样性" in result.matched
