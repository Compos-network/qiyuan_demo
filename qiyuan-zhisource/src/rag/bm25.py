"""纯 Python 的 BM25 实现（Okapi BM25）。

语料规模在万级以内时足够快；生产环境可替换为 Elasticsearch / OpenSearch。
"""

from __future__ import annotations

import math
from collections import Counter
from collections.abc import Sequence


class BM25:
    def __init__(
        self,
        corpus: Sequence[Sequence[str]],
        k1: float = 1.5,
        b: float = 0.75,
    ) -> None:
        self.k1 = k1
        self.b = b
        self.doc_count = len(corpus)
        self.term_freqs = [Counter(doc) for doc in corpus]
        self.doc_lens = [len(doc) for doc in corpus]
        self.avgdl = sum(self.doc_lens) / self.doc_count if self.doc_count else 0.0

        doc_freq: Counter[str] = Counter()
        for doc in corpus:
            doc_freq.update(set(doc))
        self.idf = {
            term: math.log(1 + (self.doc_count - freq + 0.5) / (freq + 0.5))
            for term, freq in doc_freq.items()
        }

    def scores(self, query_tokens: Sequence[str]) -> list[float]:
        """返回每个文档的 BM25 分数，长度与语料一致。"""
        result = [0.0] * self.doc_count
        if not self.doc_count or self.avgdl <= 0:
            return result
        for term in query_tokens:
            idf = self.idf.get(term)
            if idf is None:
                continue
            for index, freqs in enumerate(self.term_freqs):
                freq = freqs.get(term, 0)
                if not freq:
                    continue
                norm = 1 - self.b + self.b * self.doc_lens[index] / self.avgdl
                result[index] += idf * freq * (self.k1 + 1) / (freq + self.k1 * norm)
        return result
