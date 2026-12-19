"""集中式配置。

原则：所有可变参数来自环境变量，代码中不出现任何密钥。
未配置 ``DEEPSEEK_API_KEY`` 时自动进入 Mock 模式，保证零配置也能跑通全链路。
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[1]
load_dotenv(PROJECT_ROOT / ".env")


def _as_bool(raw: str | None, default: bool = False) -> bool:
    if raw is None or raw.strip() == "":
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _as_int(raw: str | None, default: int) -> int:
    if raw is None or raw.strip() == "":
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def _as_float(raw: str | None, default: float) -> float:
    if raw is None or raw.strip() == "":
        return default
    try:
        return float(raw)
    except ValueError:
        return default


def _as_path(raw: str | None, default: Path) -> Path:
    path = Path(raw).expanduser() if raw else default
    return path if path.is_absolute() else (PROJECT_ROOT / path)


def _parse_overrides(raw: str | None) -> dict[str, str]:
    """解析 ``PROMPT_OVERRIDES="rag_answer=v1,query_rewrite=v1"``。"""
    overrides: dict[str, str] = {}
    for item in (raw or "").split(","):
        name, sep, version = item.partition("=")
        if sep and name.strip() and version.strip():
            overrides[name.strip()] = version.strip()
    return overrides


@dataclass
class Settings:
    """运行期配置。默认值保证「零配置也能以 Mock 模式启动」。"""

    api_key: str = ""
    base_url: str = "https://api.deepseek.com"
    chat_model: str = "deepseek-chat"
    reasoner_model: str = "deepseek-reasoner"
    temperature: float = 0.2
    max_tokens: int = 1200
    request_timeout: float = 60.0
    max_retries: int = 2

    mock: bool = True
    embedding_backend: str = "hash"
    embedding_model: str = "text-embedding-3-small"
    embedding_base_url: str = ""
    embedding_api_key: str = ""
    embedding_dim: int = 512

    top_k: int = 5
    chunk_size: int = 420
    chunk_overlap: int = 80
    context_max_chars: int = 6000
    min_vector_score: float = 0.12

    db_path: Path = PROJECT_ROOT / "data" / "app.db"
    corpus_dir: Path = PROJECT_ROOT / "data" / "corpus"
    prompt_overrides: dict[str, str] = field(default_factory=dict)

    @classmethod
    def load(cls, env: Mapping[str, str] | None = None) -> Settings:
        source = os.environ if env is None else env
        api_key = (source.get("DEEPSEEK_API_KEY") or "").strip()
        return cls(
            api_key=api_key,
            base_url=(source.get("DEEPSEEK_BASE_URL") or "https://api.deepseek.com").rstrip("/"),
            chat_model=source.get("CHAT_MODEL", "deepseek-chat"),
            reasoner_model=source.get("REASONER_MODEL", "deepseek-reasoner"),
            temperature=_as_float(source.get("LLM_TEMPERATURE"), 0.2),
            max_tokens=_as_int(source.get("LLM_MAX_TOKENS"), 1200),
            request_timeout=_as_float(source.get("LLM_TIMEOUT"), 60.0),
            max_retries=_as_int(source.get("LLM_MAX_RETRIES"), 2),
            mock=_as_bool(source.get("LLM_MOCK"), default=not bool(api_key)),
            embedding_backend=(source.get("EMBEDDING_BACKEND") or "hash").strip().lower(),
            embedding_model=source.get("EMBEDDING_MODEL", "text-embedding-3-small"),
            embedding_base_url=(source.get("EMBEDDING_BASE_URL") or "").rstrip("/"),
            embedding_api_key=(source.get("EMBEDDING_API_KEY") or "").strip(),
            embedding_dim=_as_int(source.get("EMBEDDING_DIM"), 512),
            top_k=_as_int(source.get("TOP_K"), 5),
            chunk_size=_as_int(source.get("CHUNK_SIZE"), 420),
            chunk_overlap=_as_int(source.get("CHUNK_OVERLAP"), 80),
            context_max_chars=_as_int(source.get("CONTEXT_MAX_CHARS"), 6000),
            min_vector_score=_as_float(source.get("MIN_VECTOR_SCORE"), 0.12),
            db_path=_as_path(source.get("DB_PATH"), PROJECT_ROOT / "data" / "app.db"),
            corpus_dir=_as_path(source.get("CORPUS_DIR"), PROJECT_ROOT / "data" / "corpus"),
            prompt_overrides=_parse_overrides(source.get("PROMPT_OVERRIDES")),
        )
