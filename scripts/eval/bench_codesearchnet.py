"""Docstring-to-function retrieval evaluation on a CodeSearchNet Python sample.

The script fetches a small slice of the CodeSearchNet test split, indexes the
functions with the offline hybrid searcher, and reports Recall@k and MRR for
docstring first-line queries. It is a sampled component check, not the full
CodeSearchNet benchmark.

Example:
    python scripts/eval/bench_codesearchnet.py --corpus-size 300 --queries 30
"""

from __future__ import annotations

import argparse
import time

import httpx

from repomind_retrieval import HybridSearcher
from repomind_retrieval.chunking import CodeChunk

DATASET = "code-search-net/code_search_net"


def fetch_rows(config: str, split: str, corpus_size: int) -> list[dict]:
    rows: list[dict] = []
    for offset in range(0, corpus_size, 100):
        length = min(100, corpus_size - offset)
        resp = httpx.get(
            "https://datasets-server.huggingface.co/rows",
            params={
                "dataset": DATASET,
                "config": config,
                "split": split,
                "offset": offset,
                "length": length,
            },
            timeout=60,
        )
        resp.raise_for_status()
        rows.extend(item["row"] for item in resp.json()["rows"])
    return rows


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--corpus-size", type=int, default=300)
    parser.add_argument("--queries", type=int, default=30)
    parser.add_argument("--config", default="python")
    parser.add_argument("--split", default="test")
    args = parser.parse_args()

    rows = fetch_rows(args.config, args.split, args.corpus_size)
    chunks = [
        CodeChunk(
            content=row["whole_func_string"],
            file_path=f"{row['repository_name']}/{row['func_path_in_repository']}",
            repository_id="codesearchnet",
            language=args.config,
            chunk_type="symbol",
            symbol_name=row["func_name"],
        )
        for row in rows
    ]
    searcher = HybridSearcher()
    t0 = time.time()
    searcher.index(chunks)
    print(f"indexed {len(chunks)} functions in {time.time() - t0:.2f}s", flush=True)

    recall = {1: 0, 5: 0, 10: 0}
    mrr = 0.0
    evaluated = 0
    for row in rows[: args.queries]:
        doc = (row.get("func_documentation_string") or "").strip()
        if not doc:
            continue
        query = doc.splitlines()[0][:300]
        gold_path = f"{row['repository_name']}/{row['func_path_in_repository']}"
        gold_name = row["func_name"]
        results = searcher.search(query, top_k=10)
        rank = next(
            (
                i
                for i, result in enumerate(results, start=1)
                if result.chunk.file_path == gold_path and result.chunk.symbol_name == gold_name
            ),
            0,
        )
        evaluated += 1
        mrr += 1.0 / rank if rank else 0.0
        for k in (1, 5, 10):
            if rank and rank <= k:
                recall[k] += 1

    if evaluated:
        print(
            f"CodeSearchNet {args.config} sampled={len(chunks)} queries={evaluated} "
            f"Recall@1={recall[1] / evaluated:.3f} Recall@5={recall[5] / evaluated:.3f} "
            f"Recall@10={recall[10] / evaluated:.3f} MRR@10={mrr / evaluated:.3f}",
            flush=True,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
