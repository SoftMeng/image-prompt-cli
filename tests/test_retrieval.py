"""BM25 词法检索与分词。"""

from __future__ import annotations

from image_prompt_cli.pipeline.retrieval import bm25_search, tokenize


def test_tokenize_produces_chinese_chars_and_bigrams():
    """中文切出单字与二元组。"""
    tokens = tokenize("城市夜色")
    assert "城" in tokens and "市" in tokens
    assert "城市" in tokens and "夜色" in tokens


def test_tokenize_lowercases_english_words():
    """英文按小写单词切分。"""
    tokens = tokenize("Portrait OF Style")
    assert "portrait" in tokens
    assert "of" in tokens
    assert "style" in tokens
    assert "Portrait" not in tokens


def test_bm25_ranks_relevant_document_first():
    """明显相关的文档排在第一。"""
    documents = [
        ("portrait", "a studio portrait of a woman with soft rim light"),
        ("street", "a neon city street at night with rain reflections"),
        ("food", "a bowl of ramen with pork and egg"),
    ]
    results = bm25_search("neon city street at night", documents)
    assert results
    assert results[0][0] == "street"


def test_bm25_scores_are_sorted_descending():
    """返回结果按分数降序。"""
    documents = [
        ("a", "night street neon city"),
        ("b", "night street neon"),
        ("c", "unrelated food bowl"),
    ]
    results = bm25_search("night street neon", documents)
    scores = [score for _, score in results]
    assert scores == sorted(scores, reverse=True)


def test_bm25_respects_k_limit():
    """返回条数不超过 k。"""
    documents = [(f"d{i}", "night street neon") for i in range(5)]
    assert len(bm25_search("night street", documents, k=2)) == 2


def test_bm25_returns_empty_for_empty_documents():
    """文档列表为空时返回空列表。"""
    assert bm25_search("任何查询", []) == []
