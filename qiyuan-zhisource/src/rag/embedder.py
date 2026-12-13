"""向量化后端。

默认 ``hash``：基于 token 的带符号哈希向量，零依赖、离线可用，本质是词法相似度；
需要真正的语义检索时，把 ``EMBEDDING_BACKEND`` 切到 ``openai``，指向任意
OpenAI 兼容的 embedding 服务（如 BGE-M3、text-embedding-3-small）。
"""

from __future__ import annotations

import hashlib
import math
import time
from collections.abc import Sequence

from src.config import Settings
from src.rag.tokenize import tokenize, tokenize_query


class EmbeddingError(RuntimeError):
    """向量化失败（配置错误或远端服务异常）。"""


class Embedder:
    name = "base"

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        raise NotImplementedError

    def embed_query(self, text: str) -> list[float]:
        """查询向量。默认与文档同一套编码；哈希后端会额外做停用词过滤。"""
        return self.embed([text])[0]


def _normalize(vector: list[float]) -> list[float]:
    norm = math.sqrt(sum(value * value for value in vector))
    if norm == 0:
        return vector
    return [value / norm for value in vector]


def _stable_hash(token: str) -> int:
    """跨进程稳定的哈希，避免 Python 内置 hash 的随机化。"""
    digest = hashlib.blake2b(token.encode("utf-8"), digest_size=8).digest()
    return int.from_bytes(digest, "big")


class HashingEmbedder(Embedder):
    """带符号特征哈希（signed feature hashing）。"""

    def __init__(self, dim: int = 512) -> None:
        if dim <= 0:
            raise EmbeddingError("embedding_dim 必须为正整数")
        self.dim = dim
        self.name = f"hash-{dim}"

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        return [self._embed_tokens(tokenize(text)) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._embed_tokens(tokenize_query(text))

    def _embed_tokens(self, tokens: Sequence[str]) -> list[float]:
        vector = [0.0] * self.dim
        for token in tokens:
            hashed = _stable_hash(token)
            index = hashed % self.dim
            sign = 1.0 if (hashed >> 63) & 1 else -1.0
            vector[index] += sign
        return _normalize(vector)


class OpenAIEmbedder(Embedder):
    """OpenAI 兼容的远端 embedding。"""

    def __init__(
        self,
        model: str,
        base_url: str,
        api_key: str,
        *,
        timeout: float = 30.0,
        batch_size: int = 64,
        max_retries: int = 2,
    ) -> None:
        if not api_key:
            raise EmbeddingError("EMBEDDING_BACKEND=openai 需要单独配置 EMBEDDING_API_KEY")
        try:
            import openai
        except ImportError as exc:  # pragma: no cover - 依赖缺失时的兜底
            raise EmbeddingError("缺少 openai 依赖，请先 pip install -r requirements.txt") from exc

        self.model = model
        self.name = f"openai-{model}"
        self.batch_size = batch_size
        self.max_retries = max_retries
        kwargs = {"api_key": api_key, "timeout": timeout, "max_retries": 0}
        if base_url:
            kwargs["base_url"] = base_url
        self._client = openai.OpenAI(**kwargs)

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        if not texts:
            return []
        vectors: list[list[float]] = []
        for offset in range(0, len(texts), self.batch_size):
            batch = list(texts[offset : offset + self.batch_size])
            vectors.extend(self._embed_batch(batch))
        return vectors

    def _embed_batch(self, batch: list[str]) -> list[list[float]]:
        last_error: Exception | None = None
        for attempt in range(self.max_retries + 1):
            try:
                response = self._client.embeddings.create(model=self.model, input=batch)
                return [_normalize(list(item.embedding)) for item in response.data]
            except Exception as exc:  # noqa: BLE001 - 统一转换为域名异常
                last_error = exc
                if attempt < self.max_retries:
                    time.sleep(2**attempt)
        raise EmbeddingError(f"Embedding 调用失败: {last_error}")


def build_embedder(settings: Settings) -> Embedder:
    backend = settings.embedding_backend.strip().lower()
    if backend in ("", "hash", "local"):
        return HashingEmbedder(dim=settings.embedding_dim)
    if backend == "openai":
        return OpenAIEmbedder(
            model=settings.embedding_model,
            base_url=settings.embedding_base_url,
            api_key=settings.embedding_api_key,
        )
    raise EmbeddingError(
        f"未知的 EMBEDDING_BACKEND: {settings.embedding_backend}，可选 hash / openai"
    )
