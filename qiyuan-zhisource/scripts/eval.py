"""检索与生成评测。

默认只跑检索评测（不消耗 API 额度）：
    python -m scripts.eval

加上 --generate 才会调用大模型，统计引用覆盖率与拒答准确率：
    python -m scripts.eval --generate --top-k 5
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from src.config import PROJECT_ROOT, Settings
from src.rag.pipeline import RagPipeline

DEFAULT_DATASET = PROJECT_ROOT / "data" / "eval" / "questions.jsonl"


def load_cases(path: Path) -> list[dict]:
    cases: list[dict] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            cases.append(json.loads(line))
    return cases


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="启元·知源 评测脚本")
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--top-k", type=int, default=None)
    parser.add_argument("--generate", action="store_true", help="同时评测生成质量")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    settings = Settings.load()
    pipeline = RagPipeline(settings)
    cases = load_cases(args.dataset)
    top_k = args.top_k or settings.top_k

    if pipeline.store.stats()["documents"] == 0:
        print("知识库为空，请先执行：python -m scripts.ingest")
        return 1

    print(f"数据集：{args.dataset}（{len(cases)} 条）")
    print(f"检索参数：top_k={top_k}, embedder={pipeline.embedder.name}\n")

    hits = 0
    total = 0
    reciprocal_rank = 0.0
    refusal_total = 0
    refusal_hit = 0
    rows: list[tuple[str, str, str]] = []

    for case in cases:
        expected = case.get("expected_doc")
        if case.get("expect_no_retrieval"):
            refusal_total += 1
            results = pipeline.retrieve(case["question"], top_k=top_k)
            if not results:
                refusal_hit += 1
            rows.append(
                (
                    case["question"],
                    "（应硬拒答）",
                    "无结果" if not results else f"误召回 {len(results)} 条",
                )
            )
            continue
        if not expected:
            continue
        total += 1
        results = pipeline.retrieve(case["question"], top_k=top_k)
        rank = next(
            (index for index, item in enumerate(results, start=1) if item.chunk.doc_id == expected),
            None,
        )
        if rank is not None:
            hits += 1
            reciprocal_rank += 1 / rank
        rows.append(
            (
                case["question"],
                expected,
                str(rank) if rank is not None else "未命中",
            )
        )

    print("== 检索评测 ==")
    print(f"Hit@{top_k}: {hits}/{total} = {hits / total:.1%}" if total else "无样本")
    print(f"MRR: {reciprocal_rank / total:.3f}" if total else "MRR: -")
    if refusal_total:
        print(f"硬拒答（检索无结果）: {refusal_hit}/{refusal_total}")
    print("\n| # | 问题 | 期望文档 | 命中排名 |")
    print("| --- | --- | --- | --- |")
    for index, (question, expected, rank) in enumerate(rows, start=1):
        print(f"| {index} | {question} | {expected} | {rank} |")

    soft_refusal = sum(
        1 for case in cases if case.get("expect_refusal") and not case.get("expect_no_retrieval")
    )
    if soft_refusal:
        print(f"\n另有 {soft_refusal} 条领域内无答案样本，仅在 --generate 中评测软拒答。")

    if not args.generate:
        print("\n提示：加 --generate 可评测引用覆盖率与拒答准确率（会调用真实模型）。")
        return 0

    if pipeline.llm.is_mock:
        print("\n[Mock 模式] 跳过生成评测：请配置 DEEPSEEK_API_KEY 后重试。")
        return 0

    print("\n== 生成评测 ==")
    cited_total = 0
    valid_citation = 0
    refusal_expected = 0
    refusal_hit = 0
    for case in cases:
        answer = pipeline.answer(case["question"], top_k=top_k)
        if answer.cited:
            cited_total += 1
        if answer.cited and not answer.invalid_citations:
            valid_citation += 1
        if case.get("expect_refusal"):
            refusal_expected += 1
            if not answer.cited or "无法确定" in answer.answer:
                refusal_hit += 1
    print(f"有引用的回答: {cited_total}/{len(cases)}")
    print(f"引用全部有效: {valid_citation}/{len(cases)}")
    if refusal_expected:
        print(f"拒答准确率: {refusal_hit}/{refusal_expected}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
