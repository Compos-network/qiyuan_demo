"""混合检索：BM25 + 向量，使用 RRF 融合。

RRF（Reciprocal Rank Fusion）只看排名、不看原始分数量纲，天然适合融合
「BM25 分数」和「余弦相似度」这两种不可比的分数。
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from src.rag.bm25 import BM25
from src.rag.chunker import Chunk
from src.rag.embedder import Embedder
from src.rag.tokenize import tokenize, tokenize_query


@dataclass(frozen=True)
class RetrievedChunk:
    chunk: Chunk
    score: float
    bm25_score: float
    vector_score: float
    bm25_rank: int | None = None
    vector_rank: int | None = None


def _dot(left: Sequence[float], right: Sequence[float]) -> float:
    return sum(a * b for a, b in zip(left, right, strict=False))


class HybridRetriever:
    def __init__(
        self,
        chunks: Sequence[Chunk],
        embedder: Embedder,
        *,
        vectors: Sequence[Sequence[float]] | None = None,
        rrf_k: int = 60,
        min_vector_score: float = 0.12,
    ) -> None:
        self.chunks = list(chunks)
        self.embedder = embedder
        self.rrf_k = rrf_k
        self.min_vector_score = min_vector_score
        self._bm25 = BM25([tokenize(chunk.text) for chunk in self.chunks])
        if vectors is not None:
            if len(vectors) != len(self.chunks):
                raise ValueError("vectors 数量必须与 chunks 一致")
            self._vectors = [list(vector) for vector in vectors]
        else:
            self._vectors = (
                embedder.embed([chunk.text for chunk in self.chunks]) if self.chunks else []
            )

    def search(
        self,
        query: str,
        top_k: int = 5,
        candidate_k: int = 30,
    ) -> list[RetrievedChunk]:
        if not self.chunks:
            return []
        query_tokens = tokenize_query(query)
        if not query_tokens:
            return []

        bm25_scores = self._bm25.scores(query_tokens)
        query_vector = self.embedder.embed_query(query)
        vector_scores = [_dot(query_vector, vector) for vector in self._vectors]

        # 低相关度兜底：BM25 与向量都没有信号时直接返回空，交给上层拒答。
        if max(bm25_scores) <= 0 and max(vector_scores) < self.min_vector_score:
            return []

        candidate_k = max(candidate_k, top_k)
        bm25_order = sorted(
            range(len(self.chunks)),
            key=lambda index: bm25_scores[index],
            reverse=True,
        )[:candidate_k]
        vector_order = sorted(
            range(len(self.chunks)),
            key=lambda index: vector_scores[index],
            reverse=True,
        )[:candidate_k]

        fused: dict[int, float] = {}
        bm25_ranks: dict[int, int] = {}
        vector_ranks: dict[int, int] = {}
        for rank, index in enumerate(bm25_order, start=1):
            if bm25_scores[index] <= 0:
                continue
            fused[index] = fused.get(index, 0.0) + 1.0 / (self.rrf_k + rank)
            bm25_ranks[index] = rank
        for rank, index in enumerate(vector_order, start=1):
            if vector_scores[index] <= 0:
                continue
            fused[index] = fused.get(index, 0.0) + 1.0 / (self.rrf_k + rank)
            vector_ranks[index] = rank

        ranked = sorted(
            fused.items(),
            key=lambda item: (
                -item[1],
                -bm25_scores[item[0]],
                item[0],
            ),
        )
        return [
            RetrievedChunk(
                chunk=self.chunks[index],
                score=score,
                bm25_score=bm25_scores[index],
                vector_score=vector_scores[index],
                bm25_rank=bm25_ranks.get(index),
                vector_rank=vector_ranks.get(index),
            )
            for index, score in ranked[:top_k]
        ]
