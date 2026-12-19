from src.rag.chunker import chunk_text


def test_chunks_keep_section_metadata() -> None:
    text = """# 总标题

## 第一节

这是第一句。这是第二句。

## 第二节

这是第三节。这是第四节。
"""
    chunks = chunk_text(
        doc_id="doc",
        title="总标题",
        source="doc.md",
        text=text,
        size=40,
        overlap=10,
    )
    assert chunks
    assert {chunk.section for chunk in chunks} == {"第一节", "第二节"}
    assert all(chunk.doc_id == "doc" for chunk in chunks)
    assert all(chunk.title == "总标题" for chunk in chunks)
    assert [chunk.index for chunk in chunks] == list(range(len(chunks)))


def test_overlap_is_preserved_across_chunks() -> None:
    text = "这是第一句。这是第二句。这是第三句。这是第四句。"
    chunks = chunk_text(
        doc_id="doc",
        title="标题",
        source="doc.md",
        text=text,
        size=12,
        overlap=6,
    )
    assert len(chunks) >= 2
    assert chunks[1].text.startswith("这是第二句。")


def test_chunk_size_budget() -> None:
    text = "".join(f"第{index}句内容比较长一些。" for index in range(20))
    size, overlap = 30, 8
    chunks = chunk_text(
        doc_id="doc",
        title="标题",
        source="doc.md",
        text=text,
        size=size,
        overlap=overlap,
    )
    assert chunks
    assert all(len(chunk.text) <= size + overlap for chunk in chunks)
    assert all(chunk.text.strip() for chunk in chunks)


def test_long_sentence_is_hard_split() -> None:
    text = "长" * 50 + "。"
    chunks = chunk_text(
        doc_id="doc",
        title="标题",
        source="doc.md",
        text=text,
        size=20,
        overlap=5,
    )
    assert len(chunks) >= 3
    assert all(len(chunk.text) <= 20 for chunk in chunks)


def test_char_start_within_document() -> None:
    text = "# 标题\n\n## 章节\n\n" + "内容。" * 100
    chunks = chunk_text(
        doc_id="doc",
        title="标题",
        source="doc.md",
        text=text,
        size=50,
        overlap=10,
    )
    assert all(0 <= chunk.char_start < len(text) for chunk in chunks)


def test_empty_document_returns_no_chunks() -> None:
    assert (
        chunk_text(
            doc_id="doc",
            title="标题",
            source="doc.md",
            text="   \n\n  ",
        )
        == []
    )
