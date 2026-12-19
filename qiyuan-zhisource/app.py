"""Streamlit 展示层。

只负责交互与渲染；检索、Prompt、LLM 调用全部在 ``src.rag.pipeline`` 中，
保证同一套核心逻辑可以被 CLI 与 Web 复用。
"""

from __future__ import annotations

import streamlit as st

from src.config import Settings
from src.memory.conversation import Conversation
from src.rag.pipeline import DoneEvent, RagPipeline, TokenEvent

st.set_page_config(
    page_title="启元·知源",
    page_icon="🌱",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    .block-container { padding-top: 2.2rem; max-width: 1100px; }
    [data-testid="stChatMessage"] { border-radius: 14px; }
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_resource(show_spinner=False)
def get_pipeline() -> RagPipeline:
    return RagPipeline(Settings.load())


def render_sources(meta: dict) -> None:
    sources = meta.get("sources") or []
    if not sources:
        return
    with st.expander(f"📎 参考来源（{len(sources)} 段）"):
        for item in sources:
            section = f" · {item['section']}" if item.get("section") else ""
            st.markdown(f"**[{item['id']}] {item['title']}**{section}")
            st.caption(
                f"doc={item['doc_id']} · BM25={item['bm25']:.2f} · 向量相似度={item['vector']:.2f}"
            )
            st.markdown(f"> {item['text'][:600]}")


def render_meta(meta: dict) -> None:
    parts: list[str] = []
    if meta.get("latency_ms") is not None:
        parts.append(f"⏱ {meta['latency_ms']} ms")
    if meta.get("prompt"):
        parts.append(f"🧩 {meta['prompt']}")
    if meta.get("search_query"):
        parts.append(f"🔎 {meta['search_query']}")
    if meta.get("invalid_citations"):
        parts.append(f"⚠️ 越界引用 {meta['invalid_citations']}")
    if parts:
        st.caption(" · ".join(parts))


pipeline = get_pipeline()
settings = pipeline.settings

if "conversation" not in st.session_state:
    st.session_state.conversation = Conversation()
conversation: Conversation = st.session_state.conversation

# ---------------- 侧边栏 ----------------
with st.sidebar:
    st.title("🌱 启元·知源")
    st.caption("可溯源的垂直领域知识智能体")

    if pipeline.llm.is_mock:
        st.warning(
            "演示模式：未配置 DEEPSEEK_API_KEY，回答为占位内容。\n\n"
            "在 `.env` 中填入 Key 后重启即可调用真实模型。",
            icon="🧪",
        )
    else:
        st.success(f"已连接 `{pipeline.llm.model}`", icon="✅")

    st.divider()
    st.subheader("📚 知识库")
    stats = pipeline.store.stats()
    st.caption(f"{stats['documents']} 篇文档 · {stats['chunks']} 个片段")

    if st.button("一键加载示例语料", use_container_width=True):
        with st.spinner("正在切块并建立索引…"):
            results = pipeline.ingest_dir(settings.corpus_dir)
        added = sum(1 for item in results if not item.skipped)
        st.success(f"新增 {added} 篇，跳过重复 {len(results) - added} 篇")

    uploads = st.file_uploader(
        "上传 Markdown / TXT",
        type=["md", "markdown", "txt"],
        accept_multiple_files=True,
        help="支持 UTF-8 / GB18030 编码；重复内容会自动跳过。",
    )
    if uploads and st.button("写入知识库", use_container_width=True):
        added = 0
        skipped = 0
        errors: list[str] = []
        for file in uploads:
            try:
                result = pipeline.ingest_upload(file.name, file.getvalue())
                if result.skipped:
                    skipped += 1
                else:
                    added += 1
            except Exception as exc:  # noqa: BLE001 - 单文件失败不应中断整批
                errors.append(f"{file.name}: {exc}")
        st.success(f"新增 {added} 篇，跳过重复 {skipped} 篇")
        for error in errors:
            st.error(error)

    documents = pipeline.store.list_documents()
    for document in documents:
        left, right = st.columns([5, 1])
        with left:
            st.markdown(f"**{document.title}**")
            st.caption(f"{document.id} · {document.chunk_count} 块")
        with right:
            if st.button("删除", key=f"delete-{document.id}"):
                pipeline.store.delete_document(document.id)
                pipeline.refresh()
                st.rerun()

    if documents and st.button("清空知识库", use_container_width=True):
        pipeline.store.clear()
        pipeline.refresh()
        st.rerun()

    st.divider()
    top_k = st.slider(
        "检索条数 top_k",
        min_value=1,
        max_value=10,
        value=max(1, min(settings.top_k, 10)),
    )
    prompt_versions = pipeline.prompts.versions("rag_answer")
    prompt_version = st.selectbox(
        "Prompt 版本（A/B）",
        prompt_versions,
        index=len(prompt_versions) - 1,
    )
    pipeline.settings.prompt_overrides["rag_answer"] = prompt_version

    if st.button("清空当前对话", use_container_width=True):
        st.session_state.conversation = Conversation()
        st.rerun()

    st.divider()
    index_stats = pipeline.stats()
    st.caption(
        f"索引 {index_stats['index_chunks']} 块 · {index_stats['embedder']} · {index_stats['llm']}"
    )

# ---------------- 主区域 ----------------
st.title("让每一个回答，都回到知识的源头")
st.markdown(
    "上传领域文档，用自然语言提问。每个结论都带 `[S1]` 引用，"
    "可展开查看原文；资料不足时它会明确说「无法确定」，而不是编造。"
)

if not documents:
    st.info("知识库为空：点击左侧「一键加载示例语料」，或上传自己的 Markdown / TXT 文件。")

for message in conversation.messages:
    with st.chat_message(message.role):
        st.markdown(message.content)
        render_sources(message.meta)
        render_meta(message.meta)

question = st.chat_input("例如：A2 代码组的评审更看重什么？")
if question:
    history = conversation.history()
    conversation.add("user", question)
    with st.chat_message("user"):
        st.markdown(question)

    with st.chat_message("assistant"):
        placeholder = st.empty()
        buffer: list[str] = []
        done: DoneEvent | None = None
        try:
            for event in pipeline.stream_answer(
                question,
                history=history,
                top_k=top_k,
            ):
                if isinstance(event, TokenEvent):
                    buffer.append(event.text)
                    placeholder.markdown("".join(buffer) + "▌")
                else:
                    done = event
        except Exception as exc:  # noqa: BLE001 - 前端兜底，避免整页崩溃
            st.error(f"生成失败：{exc}")

        final_text = done.answer.answer if done else "".join(buffer)
        placeholder.markdown(final_text)

        meta: dict = {}
        if done is not None:
            answer = done.answer
            meta = {
                "latency_ms": answer.latency_ms,
                "prompt": f"{answer.prompt_name}@{answer.prompt_version}",
                "search_query": answer.search_query,
                "invalid_citations": answer.invalid_citations,
                "sources": [
                    {
                        "id": f"S{index}",
                        "doc_id": item.chunk.doc_id,
                        "title": item.chunk.title,
                        "section": item.chunk.section,
                        "bm25": item.bm25_score,
                        "vector": item.vector_score,
                        "text": item.chunk.text,
                    }
                    for index, item in enumerate(answer.sources, start=1)
                ],
            }
            render_sources(meta)
            render_meta(meta)

    conversation.add("assistant", final_text, meta)
