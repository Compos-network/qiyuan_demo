from pathlib import Path

from src.config import Settings
from src.rag.pipeline import (
    REFUSAL,
    DoneEvent,
    RagPipeline,
    TokenEvent,
    parse_citations,
)

API_DOC = """# API 笔记

## 限流处理

调用 API 遇到 429 限流时，应该采用指数退避重试，而不是立即失败。

## 模型选择

deepseek-chat 适合 RAG 问答，deepseek-reasoner 适合复杂推理。
"""


def make_pipeline(tmp_path: Path) -> RagPipeline:
    settings = Settings(
        mock=True,
        db_path=tmp_path / "test.db",
        chunk_size=100,
        chunk_overlap=20,
        embedding_dim=128,
        top_k=3,
    )
    return RagPipeline(settings)


def test_end_to_end_answer_has_sources_and_citations(tmp_path: Path) -> None:
    pipeline = make_pipeline(tmp_path)
    pipeline.ingest_text(
        title="API 笔记",
        text=API_DOC,
        source="api.md",
        doc_id="api",
    )
    answer = pipeline.answer("调用 API 遇到 429 应该怎么处理？")

    assert answer.sources
    assert answer.sources[0].chunk.doc_id == "api"
    assert answer.cited
    assert answer.invalid_citations == []
    assert answer.prompt_version == "v2"
    assert "演示模式" in answer.answer


def test_stream_ends_with_done_event(tmp_path: Path) -> None:
    pipeline = make_pipeline(tmp_path)
    pipeline.ingest_text(
        title="API 笔记",
        text=API_DOC,
        source="api.md",
        doc_id="api",
    )
    events = list(pipeline.stream_answer("429 怎么处理？"))
    assert any(isinstance(event, TokenEvent) for event in events)
    assert isinstance(events[-1], DoneEvent)
    assert events[-1].answer.answer


def test_empty_knowledge_base_refuses(tmp_path: Path) -> None:
    pipeline = make_pipeline(tmp_path)
    answer = pipeline.answer("启元是什么？")
    assert answer.answer == REFUSAL
    assert answer.sources == []
    assert answer.cited == []


def test_duplicate_ingest_is_skipped(tmp_path: Path) -> None:
    pipeline = make_pipeline(tmp_path)
    first = pipeline.ingest_text(
        title="API 笔记",
        text=API_DOC,
        source="api.md",
        doc_id="api",
    )
    second = pipeline.ingest_text(
        title="API 笔记",
        text=API_DOC,
        source="api.md",
        doc_id="api",
    )
    assert first.skipped is False
    assert second.skipped is True
    assert pipeline.store.stats()["documents"] == 1


def test_gb18030_file_is_decoded(tmp_path: Path) -> None:
    path = tmp_path / "gbk.md"
    path.write_bytes("# GBK 文档\n\n这是国标编码的内容。".encode("gb18030"))
    pipeline = make_pipeline(tmp_path)
    result = pipeline.ingest_file(path)
    assert result.doc_id == "gbk"
    assert result.chunks >= 1


def test_parse_citations_detects_out_of_range() -> None:
    cited, invalid = parse_citations("依据 [S1] 与 [S3]，参考 [S9]", 2)
    assert cited == [1]
    assert invalid == [3, 9]
