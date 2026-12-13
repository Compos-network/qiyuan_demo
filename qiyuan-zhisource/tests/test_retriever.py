from src.rag.chunker import chunk_text
from src.rag.embedder import HashingEmbedder
from src.rag.retriever import HybridRetriever


def build_chunks() -> list:
    api_text = """# API 笔记

## 限流处理

调用 API 遇到 429 限流时，应该采用指数退避重试。
"""
    rag_text = """# RAG 手册

## 混合检索

BM25 擅长精确匹配，向量检索擅长语义相似，两者用 RRF 融合。
"""
    return [
        *chunk_text(
            doc_id="api",
            title="API 笔记",
            source="api.md",
            text=api_text,
            size=80,
            overlap=10,
        ),
        *chunk_text(
            doc_id="rag",
            title="RAG 手册",
            source="rag.md",
            text=rag_text,
            size=80,
            overlap=10,
        ),
    ]


def test_bm25_hit_ranks_expected_document_first() -> None:
    retriever = HybridRetriever(build_chunks(), HashingEmbedder(dim=256))
    results = retriever.search("429 限流怎么处理", top_k=3)
    assert results
    assert results[0].chunk.doc_id == "api"


def test_vector_signal_also_returns_results() -> None:
    retriever = HybridRetriever(build_chunks(), HashingEmbedder(dim=256))
    results = retriever.search("BM25 与向量如何融合", top_k=3)
    assert results
    assert any(item.chunk.doc_id == "rag" for item in results)


def test_unrelated_query_returns_empty() -> None:
    retriever = HybridRetriever(
        build_chunks(),
        HashingEmbedder(dim=256),
        min_vector_score=0.99,
    )
    assert retriever.search("zzzz qqqq", top_k=3) == []


def test_out_of_domain_question_returns_empty() -> None:
    retriever = HybridRetriever(build_chunks(), HashingEmbedder(dim=256))
    assert retriever.search("今天天气怎么样", top_k=3) == []


def test_empty_index_returns_empty() -> None:
    retriever = HybridRetriever([], HashingEmbedder(dim=64))
    assert retriever.search("任意问题", top_k=3) == []
