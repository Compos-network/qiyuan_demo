"""命令行问答，用于不启动 Web 的快速验证。

用法：
    python -m scripts.ask "A2 代码组的评审更看重什么？"
    python -m scripts.ask "..." --show-context
"""

from __future__ import annotations

import argparse
import sys

from src.config import Settings
from src.rag.pipeline import RagPipeline, TokenEvent


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="启元·知源 命令行问答")
    parser.add_argument("question", nargs="?", default=None, help="要提问的问题")
    parser.add_argument("--top-k", type=int, default=None, help="检索条数")
    parser.add_argument(
        "--show-context",
        action="store_true",
        help="打印检索到的片段与分数",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    question = args.question or input("问题：").strip()
    if not question:
        print("问题不能为空", file=sys.stderr)
        return 1

    pipeline = RagPipeline(Settings.load())
    if pipeline.llm.is_mock:
        print("[Mock 模式] 未配置 DEEPSEEK_API_KEY，以下为占位回答。\n")

    for event in pipeline.stream_answer(question, top_k=args.top_k):
        if isinstance(event, TokenEvent):
            print(event.text, end="", flush=True)
            continue

        answer = event.answer
        print("\n")
        if answer.sources:
            print("参考来源：")
            for index, item in enumerate(answer.sources, start=1):
                print(
                    f"  [S{index}] {item.chunk.title} · {item.chunk.section}"
                    f"  (BM25={item.bm25_score:.2f}, cos={item.vector_score:.2f})"
                )
                if args.show_context:
                    print(f"       {item.chunk.text[:300]}")
        print(
            f"\n耗时 {answer.latency_ms} ms · Prompt {answer.prompt_name}@"
            f"{answer.prompt_version} · 检索式：{answer.search_query}"
        )
        if answer.invalid_citations:
            print(f"警告：模型引用了不存在的来源 {answer.invalid_citations}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
