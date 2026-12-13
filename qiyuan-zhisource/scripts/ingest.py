"""把语料目录写入 SQLite 知识库。

用法：
    python -m scripts.ingest                 # 入库 data/corpus
    python -m scripts.ingest path/to/docs    # 入库指定目录
    python -m scripts.ingest --reset         # 清空后重新入库
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from src.config import Settings
from src.rag.pipeline import RagPipeline


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="启元·知源 知识库入库工具")
    parser.add_argument(
        "path",
        nargs="?",
        default=None,
        help="语料文件或目录，默认使用 data/corpus",
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        help="入库前清空现有知识库",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    settings = Settings.load()
    pipeline = RagPipeline(settings)

    if args.reset:
        pipeline.store.clear()
        pipeline.refresh()
        print("已清空知识库")

    target = Path(args.path) if args.path else settings.corpus_dir
    if not target.exists():
        print(f"路径不存在: {target}", file=sys.stderr)
        return 1

    results = [pipeline.ingest_file(target)] if target.is_file() else pipeline.ingest_dir(target)

    print(f"{'状态':<6} {'文档 ID':<24} {'块数':>4}  标题")
    print("-" * 78)
    for result in results:
        status = "跳过" if result.skipped else "新增"
        print(f"{status:<6} {result.doc_id:<24} {result.chunks:>4}  {result.title}")

    stats = pipeline.stats()
    print("-" * 78)
    print(
        f"完成：{stats['documents']} 篇文档 / {stats['chunks']} 个片段；"
        f"LLM={stats['llm']}，Embedder={stats['embedder']}"
    )
    if pipeline.llm.is_mock:
        print("提示：未配置 DEEPSEEK_API_KEY，当前为 Mock 模式，可先验证检索链路。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
