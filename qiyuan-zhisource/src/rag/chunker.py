"""面向中文文档的切块器。

策略：
1. 按空行切段落，识别 Markdown 标题，chunk 继承「文档标题 + 章节标题」；
2. 按中文句末标点切句，再按字符预算装箱；
3. 相邻 chunk 保留 overlap 个字符的尾部句子，缓解边界信息丢失。
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass

_HEADING = re.compile(r"^#{1,6}\s+(.+?)\s*$")
_SENTENCE = re.compile(r"[^。！？!?；;\n]+[。！？!?；;]?")


@dataclass(frozen=True)
class Chunk:
    id: str
    doc_id: str
    title: str
    source: str
    index: int
    section: str
    text: str
    char_start: int


def _iter_paragraphs(text: str) -> Iterator[tuple[int, str]]:
    """产出 (字符偏移, 段落文本)，段落以空行分隔。"""
    offset = 0
    start = 0
    buffer: list[str] = []
    for line in text.splitlines(keepends=True):
        if line.strip():
            if not buffer:
                start = offset
            buffer.append(line)
        elif buffer:
            yield start, "".join(buffer).strip()
            buffer = []
        offset += len(line)
    if buffer:
        yield start, "".join(buffer).strip()


def _split_heading(paragraph: str) -> tuple[str | None, str, int]:
    """若段落首行是标题，返回 (标题, 标题后的正文, 消耗的字符数)。"""
    first, _, rest = paragraph.partition("\n")
    match = _HEADING.match(first)
    if not match:
        return None, paragraph, 0
    return match.group(1).strip(), rest.strip(), len(first) + 1


def _sentences(text: str) -> list[tuple[str, int]]:
    """产出 (句子, 相对偏移)，保留句末标点。"""
    result: list[tuple[str, int]] = []
    for match in _SENTENCE.finditer(text):
        raw = match.group()
        cleaned = raw.strip()
        if not cleaned:
            continue
        leading = len(raw) - len(raw.lstrip())
        result.append((cleaned, match.start() + leading))
    return result


def _pack(sentences: list[tuple[str, int]], size: int, overlap: int) -> list[tuple[str, int]]:
    """把句子装箱成 chunk，返回 (文本, 相对偏移)。"""
    if size <= 0:
        raise ValueError("chunk_size 必须为正整数")
    overlap = max(0, min(overlap, size // 2))

    packed: list[tuple[str, int]] = []
    current: list[tuple[str, int]] = []
    current_len = 0

    def flush() -> None:
        nonlocal current, current_len
        if current:
            packed.append(("".join(text for text, _ in current), current[0][1]))
            current = []
            current_len = 0

    for sentence, offset in sentences:
        if len(sentence) > size:
            flush()
            for start in range(0, len(sentence), size):
                packed.append((sentence[start : start + size], offset + start))
            continue

        if current and current_len + len(sentence) > size:
            packed.append(("".join(text for text, _ in current), current[0][1]))
            tail: list[tuple[str, int]] = []
            tail_len = 0
            for item in reversed(current):
                if tail_len + len(item[0]) > overlap:
                    break
                tail.insert(0, item)
                tail_len += len(item[0])
            current = tail
            current_len = tail_len

        current.append((sentence, offset))
        current_len += len(sentence)

    flush()
    return [(text, offset) for text, offset in packed if text.strip()]


def chunk_text(
    *,
    doc_id: str,
    title: str,
    source: str,
    text: str,
    size: int = 420,
    overlap: int = 80,
) -> list[Chunk]:
    """把一篇文档切成带章节元数据的 chunk 列表。"""
    normalized = text.replace("\r\n", "\n").replace("\r", "\n").strip()
    if not normalized:
        return []

    sections: list[tuple[str, int, str]] = []
    current_section = title
    buffer: list[str] = []
    buffer_start = 0

    def flush_section() -> None:
        nonlocal buffer
        if buffer:
            sections.append((current_section, buffer_start, "\n\n".join(buffer)))
            buffer = []

    for offset, paragraph in _iter_paragraphs(normalized):
        heading, rest, consumed = _split_heading(paragraph)
        if heading is not None:
            flush_section()
            current_section = heading
            if rest:
                buffer_start = offset + consumed
                buffer.append(rest)
        else:
            if not buffer:
                buffer_start = offset
            buffer.append(paragraph)
    flush_section()

    chunks: list[Chunk] = []
    index = 0
    for section, section_start, body in sections:
        for piece, piece_offset in _pack(_sentences(body), size, overlap):
            chunks.append(
                Chunk(
                    id=f"{doc_id}#{index:03d}",
                    doc_id=doc_id,
                    title=title,
                    source=source,
                    index=index,
                    section=section or title,
                    text=piece,
                    char_start=section_start + piece_offset,
                )
            )
            index += 1
    return chunks
