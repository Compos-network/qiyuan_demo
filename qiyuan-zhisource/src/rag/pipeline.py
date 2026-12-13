"""RAG 主流程：入库 → 检索 → Prompt → 流式生成 → 引用校验。

这一层不依赖 Streamlit，可被 CLI、Web、批处理任务复用；
前端只消费 ``TokenEvent`` / ``DoneEvent`` 两种事件。
"""

from __future__ import annotations

import hashlib
import logging
import re
import time
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from src.config import Settings
from src.llm.client import BaseLLM, LLMError, build_llm
from src.llm.prompts import REGISTRY, PromptError, PromptRegistry
from src.memory.conversation import render_history
from src.rag.chunker import chunk_text
from src.rag.embedder import Embedder, build_embedder
from src.rag.retriever import HybridRetriever, RetrievedChunk
from src.rag.store import Store

logger = logging.getLogger(__name__)

REFUSAL = "根据现有资料无法确定。建议补充相关文档，或换一种问法。"
_CITATION = re.compile(r"\[S(\d+)\]")
_TITLE = re.compile(r"^#\s+(.+?)\s*$", re.MULTILINE)
_SUFFIXES = {".md", ".markdown", ".txt"}


@dataclass(frozen=True)
class IngestResult:
    doc_id: str
    title: str
    chunks: int
    skipped: bool = False


@dataclass(frozen=True)
class TokenEvent:
    text: str


@dataclass(frozen=True)
class RagAnswer:
    question: str
    answer: str
    search_query: str
    sources: list[RetrievedChunk]
    prompt_name: str
    prompt_version: str
    latency_ms: int
    cited: list[int] = field(default_factory=list)
    invalid_citations: list[int] = field(default_factory=list)

    @property
    def citation_coverage(self) -> float:
        if not self.sources:
            return 0.0
        return len(self.cited) / len(self.sources)

    def to_dict(self) -> dict[str, object]:
        return {
            "question": self.question,
            "answer": self.answer,
            "search_query": self.search_query,
            "prompt": f"{self.prompt_name}@{self.prompt_version}",
            "latency_ms": self.latency_ms,
            "cited": self.cited,
            "invalid_citations": self.invalid_citations,
            "citation_coverage": round(self.citation_coverage, 3),
            "sources": [
                {
                    "rank": index,
                    "doc_id": item.chunk.doc_id,
                    "title": item.chunk.title,
                    "section": item.chunk.section,
                    "score": round(item.score, 6),
                    "bm25": round(item.bm25_score, 3),
                    "vector": round(item.vector_score, 3),
                    "text": item.chunk.text,
                }
                for index, item in enumerate(self.sources, start=1)
            ],
        }


@dataclass(frozen=True)
class DoneEvent:
    answer: RagAnswer


def decode_bytes(data: bytes) -> str:
    for encoding in ("utf-8-sig", "utf-8", "gb18030"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise ValueError("无法识别文件编码，请使用 UTF-8 / GB18030 保存后重试")


def slugify(raw: str) -> str:
    slug = re.sub(r"[^\w-]+", "-", raw.strip(), flags=re.UNICODE).strip("-").lower()
    if slug:
        return slug[:60]
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:8]


def extract_title(text: str) -> str:
    match = _TITLE.search(text)
    return match.group(1).strip() if match else ""


def parse_citations(text: str, source_count: int) -> tuple[list[int], list[int]]:
    numbers = sorted({int(item) for item in _CITATION.findall(text)})
    cited = [item for item in numbers if 1 <= item <= source_count]
    invalid = [item for item in numbers if item < 1 or item > source_count]
    return cited, invalid


class RagPipeline:
    def __init__(
        self,
        settings: Settings,
        *,
        llm: BaseLLM | None = None,
        store: Store | None = None,
        embedder: Embedder | None = None,
        prompts: PromptRegistry | None = None,
    ) -> None:
        self.settings = settings
        self.llm = llm or build_llm(settings)
        self.store = store or Store(settings.db_path)
        self.embedder = embedder or build_embedder(settings)
        self.prompts = prompts or REGISTRY
        self._vector_cache: dict[str, list[float]] = {}
        self.retriever = self._build_retriever()

    # ---- 索引 -----------------------------------------------------
    def _build_retriever(self) -> HybridRetriever:
        chunks = self.store.load_chunks()
        keys = [
            f"{self.embedder.name}:{hashlib.sha1(chunk.text.encode('utf-8')).hexdigest()}"
            for chunk in chunks
        ]
        missing = [
            (chunk, key)
            for chunk, key in zip(chunks, keys, strict=True)
            if key not in self._vector_cache
        ]
        if missing:
            fresh = self.embedder.embed([chunk.text for chunk, _ in missing])
            for (_, key), vector in zip(missing, fresh, strict=True):
                self._vector_cache[key] = vector
        if len(self._vector_cache) > 10_000:
            self._vector_cache = {
                key: self._vector_cache[key] for key in keys if key in self._vector_cache
            }
        vectors = [self._vector_cache[key] for key in keys]
        return HybridRetriever(
            chunks,
            self.embedder,
            vectors=vectors,
            min_vector_score=self.settings.min_vector_score,
        )

    def refresh(self) -> None:
        self.retriever = self._build_retriever()

    # ---- 入库 -----------------------------------------------------
    def ingest_text(
        self,
        *,
        title: str,
        text: str,
        source: str = "",
        doc_id: str | None = None,
        refresh: bool = True,
    ) -> IngestResult:
        body = text.strip()
        if not body:
            raise ValueError("文档内容为空")
        digest = hashlib.sha256(body.encode("utf-8")).hexdigest()
        existing = self.store.get_by_sha(digest)
        if existing is not None:
            return IngestResult(
                doc_id=existing.id,
                title=existing.title,
                chunks=0,
                skipped=True,
            )

        identity = doc_id or slugify(title)
        chunks = chunk_text(
            doc_id=identity,
            title=title,
            source=source or title,
            text=body,
            size=self.settings.chunk_size,
            overlap=self.settings.chunk_overlap,
        )
        if not chunks:
            raise ValueError("切块结果为空，请检查文档内容")
        self.store.upsert_document(
            doc_id=identity,
            title=title,
            source=source or title,
            sha256=digest,
            chunks=chunks,
        )
        if refresh:
            self.refresh()
        return IngestResult(doc_id=identity, title=title, chunks=len(chunks))

    def ingest_file(self, path: str | Path, *, refresh: bool = True) -> IngestResult:
        file_path = Path(path)
        text = decode_bytes(file_path.read_bytes())
        return self.ingest_text(
            title=extract_title(text) or file_path.stem,
            text=text,
            source=file_path.name,
            doc_id=file_path.stem,
            refresh=refresh,
        )

    def ingest_upload(self, filename: str, data: bytes) -> IngestResult:
        text = decode_bytes(data)
        return self.ingest_text(
            title=extract_title(text) or Path(filename).stem,
            text=text,
            source=filename,
            doc_id=Path(filename).stem,
        )

    def ingest_dir(self, directory: str | Path) -> list[IngestResult]:
        results: list[IngestResult] = []
        for path in sorted(Path(directory).iterdir()):
            if path.is_file() and path.suffix.lower() in _SUFFIXES:
                results.append(self.ingest_file(path, refresh=False))
        self.refresh()
        return results

    # ---- 检索与生成 -----------------------------------------------
    def retrieve(self, query: str, top_k: int | None = None) -> list[RetrievedChunk]:
        return self.retriever.search(
            query,
            top_k=top_k or self.settings.top_k,
        )

    def _rewrite_query(self, question: str, history_text: str) -> str:
        if not history_text.strip():
            return question
        try:
            rendered = self.prompts.render(
                "query_rewrite",
                history=history_text,
                question=question,
            )
            result = self.llm.complete(
                rendered.messages,
                temperature=0.0,
                max_tokens=80,
            )
            candidate = " ".join(result.text.strip().strip('"“”').split())
            if 0 < len(candidate) <= 200:
                return candidate
        except (PromptError, LLMError) as exc:
            logger.warning("查询改写失败，降级为原始问题: %s", exc)
        except Exception:  # noqa: BLE001 - 改写失败绝不能阻塞主流程
            logger.exception("查询改写出现未预期错误，降级为原始问题")
        return question

    def _format_context(
        self, sources: Sequence[RetrievedChunk]
    ) -> tuple[str, list[RetrievedChunk]]:
        blocks: list[str] = []
        kept: list[RetrievedChunk] = []
        used = 0
        for item in sources:
            chunk = item.chunk
            header = f"[S{len(kept) + 1}] 《{chunk.title}》"
            if chunk.section and chunk.section != chunk.title:
                header += f" · {chunk.section}"
            block = f"{header}\n{chunk.text.strip()}"
            if kept and used + len(block) > self.settings.context_max_chars:
                break
            blocks.append(block)
            kept.append(item)
            used += len(block)
        return "\n\n".join(blocks), kept

    def _refusal(
        self,
        question: str,
        search_query: str,
        start: float,
    ) -> RagAnswer:
        return RagAnswer(
            question=question,
            answer=REFUSAL,
            search_query=search_query,
            sources=[],
            prompt_name="refusal",
            prompt_version="rule",
            latency_ms=int((time.perf_counter() - start) * 1000),
        )

    def stream_answer(
        self,
        question: str,
        history: Sequence[dict[str, str]] | None = None,
        top_k: int | None = None,
    ) -> Iterator[TokenEvent | DoneEvent]:
        question = question.strip()
        start = time.perf_counter()
        if not question:
            answer = self._refusal(question, "", start)
            yield TokenEvent(answer.answer)
            yield DoneEvent(answer)
            return

        history_text = render_history(list(history or []))
        search_query = self._rewrite_query(question, history_text)
        sources = self.retrieve(search_query, top_k)
        if not sources:
            answer = self._refusal(question, search_query, start)
            yield TokenEvent(answer.answer)
            yield DoneEvent(answer)
            return

        context, kept = self._format_context(sources)
        version = self.settings.prompt_overrides.get("rag_answer")
        try:
            rendered = self.prompts.render(
                "rag_answer",
                version,
                context=context,
                question=question,
                history=history_text or "（无）",
            )
        except PromptError as exc:
            message = f"Prompt 配置错误：{exc}"
            answer = RagAnswer(
                question=question,
                answer=message,
                search_query=search_query,
                sources=kept,
                prompt_name="rag_answer",
                prompt_version=version or "latest",
                latency_ms=int((time.perf_counter() - start) * 1000),
            )
            yield TokenEvent(message)
            yield DoneEvent(answer)
            return

        buffer: list[str] = []
        try:
            for token in self.llm.stream(
                rendered.messages,
                temperature=self.settings.temperature,
                max_tokens=self.settings.max_tokens,
            ):
                buffer.append(token)
                yield TokenEvent(token)
        except LLMError as exc:
            notice = f"\n\n> ⚠️ 生成中断：{exc}\n> 已保留上方内容，请检查配置后重试。"
            buffer.append(notice)
            yield TokenEvent(notice)
        except Exception as exc:  # noqa: BLE001 - 前端兜底，避免整页崩溃
            logger.exception("生成阶段出现未预期错误")
            notice = f"\n\n> ⚠️ 生成失败：{exc}\n> 请查看日志后重试。"
            buffer.append(notice)
            yield TokenEvent(notice)

        answer_text = "".join(buffer).strip()
        if not answer_text:
            answer_text = "（模型未返回内容，请重试）"
            yield TokenEvent(answer_text)

        cited, invalid = parse_citations(answer_text, len(kept))
        answer = RagAnswer(
            question=question,
            answer=answer_text,
            search_query=search_query,
            sources=kept,
            prompt_name=rendered.name,
            prompt_version=rendered.version,
            latency_ms=int((time.perf_counter() - start) * 1000),
            cited=cited,
            invalid_citations=invalid,
        )
        yield DoneEvent(answer)

    def answer(
        self,
        question: str,
        history: Sequence[dict[str, str]] | None = None,
        top_k: int | None = None,
    ) -> RagAnswer:
        result: RagAnswer | None = None
        for event in self.stream_answer(question, history, top_k):
            if isinstance(event, DoneEvent):
                result = event.answer
        if result is None:
            raise RuntimeError("生成流程异常结束")
        return result

    def stats(self) -> dict[str, object]:
        data: dict[str, object] = dict(self.store.stats())
        data.update(
            {
                "index_chunks": len(self.retriever.chunks),
                "llm": "mock" if self.llm.is_mock else self.llm.model,
                "embedder": self.embedder.name,
            }
        )
        return data
