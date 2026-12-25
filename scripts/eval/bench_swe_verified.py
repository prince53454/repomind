"""File-level retrieval evaluation on SWE-bench Verified instances.

This script measures whether RepoMind search returns files touched by the
instance's gold patch for the issue text. It does not measure issue resolution:
RepoMind has no sandboxed test runner or code-generation loop yet.

Required environment variables:
    REPOMIND_EMAIL, REPOMIND_PASSWORD
Optional:
    REPOMIND_API_BASE (default http://127.0.0.1:8000/api/v1)

Example:
    python scripts/eval/bench_swe_verified.py \
        --repo sympy/sympy --repo-id <repository uuid> --limit 15
"""

from __future__ import annotations

import argparse
import os
import re
import sys
import time

import httpx

DATASET = "princeton-nlp/SWE-bench_Verified"
DATASET_TOTAL = 500
PAGE = 100
DIFF_RE = re.compile(r"^diff --git a/(.+?) b/(.+)$", re.MULTILINE)


def fetch_instances() -> list[dict]:
    rows: list[dict] = []
    for offset in range(0, DATASET_TOTAL, PAGE):
        resp = httpx.get(
            "https://datasets-server.huggingface.co/rows",
            params={
                "dataset": DATASET,
                "config": "default",
                "split": "test",
                "offset": offset,
                "length": PAGE,
            },
            timeout=60,
        )
        resp.raise_for_status()
        rows.extend(item["row"] for item in resp.json()["rows"])
    return rows


def gold_files(patch: str) -> set[str]:
    return {m.group(2) for m in DIFF_RE.finditer(patch or "")}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", default="django/django")
    parser.add_argument("--repo-id", required=True)
    parser.add_argument("--limit", type=int, default=10)
    parser.add_argument(
        "--api-base", default=os.environ.get("REPOMIND_API_BASE", "http://127.0.0.1:8000/api/v1")
    )
    args = parser.parse_args()

    email = os.environ.get("REPOMIND_EMAIL")
    password = os.environ.get("REPOMIND_PASSWORD")
    if not email or not password:
        print("Set REPOMIND_EMAIL and REPOMIND_PASSWORD", file=sys.stderr)
        return 2

    rows = fetch_instances()
    instances = [row for row in rows if row["repo"] == args.repo]
    print(f"dataset={DATASET} repo={args.repo} instances={len(instances)}", flush=True)

    login = httpx.post(
        f"{args.api_base}/auth/login",
        json={"email": email, "password": password},
        timeout=30,
    )
    login.raise_for_status()
    client = httpx.Client(
        base_url=args.api_base,
        headers={"Authorization": f"Bearer {login.json()['access_token']}"},
        timeout=180,
    )

    evaluated = 0
    recall5 = recall10 = 0
    mrr = 0.0
    latencies: list[float] = []
    for instance in instances[: args.limit]:
        gold = gold_files(instance["patch"])
        if not gold:
            continue
        t0 = time.time()
        resp = client.post(
            f"/repositories/{args.repo_id}/search",
            json={"query": instance["problem_statement"][:8000], "top_k": 10},
        )
        elapsed = time.time() - t0
        latencies.append(elapsed)
        if resp.status_code != 200:
            print(f"{instance['instance_id']}: search failed HTTP {resp.status_code}", flush=True)
            continue
        paths: list[str] = []
        for hit in resp.json()["results"]:
            path = hit.get("file_path")
            if path and path not in paths:
                paths.append(path)
        rank = next((i for i, path in enumerate(paths, start=1) if path in gold), 0)
        hit5 = rank > 0 and rank <= 5
        hit10 = rank > 0 and rank <= 10
        recall5 += int(hit5)
        recall10 += int(hit10)
        mrr += 1.0 / rank if rank else 0.0
        evaluated += 1
        print(
            f"{instance['instance_id']}: time={elapsed:.2f}s hit@5={hit5} hit@10={hit10} "
            f"rank={rank} gold={sorted(gold)[:3]} top={paths[:3]}",
            flush=True,
        )

    if evaluated:
        latencies.sort()
        print(
            f"\nSWE-bench Verified ({args.repo}) evaluated={evaluated} "
            f"Recall@5={recall5 / evaluated:.3f} Recall@10={recall10 / evaluated:.3f} "
            f"MRR@10={mrr / evaluated:.3f} median_search={latencies[len(latencies) // 2]:.2f}s",
            flush=True,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
