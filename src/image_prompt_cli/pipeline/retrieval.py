"""BM25 词法检索：rag 模式在无向量模型时的降级实现。"""

from __future__ import annotations

import math
import re
from collections import Counter

_CJK = re.compile(r"[一-鿿]")
_ASCII_WORD = re.compile(r"[a-z0-9]+")

K1 = 1.5
B = 0.75


def tokenize(text: str) -> list[str]:
    """中文按字 + 二元组切分，英文按词切分。"""
    lowered = text.lower()
    tokens: list[str] = list(_ASCII_WORD.findall(lowered))
    chars = [char for char in lowered if _CJK.match(char)]
    tokens.extend(chars)
    tokens.extend(first + second for first, second in zip(chars, chars[1:]))
    return tokens


def bm25_search(query: str, documents: list[tuple[str, str]], k: int = 3) -> list[tuple[str, float]]:
    """返回按相关度降序的前 k 个 (文档键, 分数)。"""
    if not documents:
        return []
    tokenized = [(key, tokenize(text)) for key, text in documents]
    lengths = [len(tokens) for _, tokens in tokenized]
    avg_length = sum(lengths) / len(lengths) or 1.0
    frequencies = [Counter(tokens) for _, tokens in tokenized]
    document_frequency: Counter[str] = Counter()
    for counter in frequencies:
        document_frequency.update(counter.keys())

    total = len(tokenized)
    query_terms = Counter(tokenize(query))
    scored: list[tuple[str, float]] = []
    for (key, _), counter, length in zip(tokenized, frequencies, lengths):
        score = 0.0
        for term in query_terms:
            if term not in counter:
                continue
            idf = math.log(1 + (total - document_frequency[term] + 0.5) / (document_frequency[term] + 0.5))
            tf = counter[term]
            denominator = tf + K1 * (1 - B + B * length / avg_length)
            score += idf * tf * (K1 + 1) / denominator
        if score > 0:
            scored.append((key, score))
    scored.sort(key=lambda item: item[1], reverse=True)
    return scored[:k]
