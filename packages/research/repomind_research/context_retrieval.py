"""Research experiment: dependency-aware context retrieval."""

from __future__ import annotations

import json
import random
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

SEED = 42


@dataclass
class RepoFile:
    path: str
    content: str
    imports: list[str]


@dataclass
class Query:
    text: str
    gold: list[str]


def build_repo() -> list[RepoFile]:
    random.seed(SEED)
    files = [
        RepoFile(
            "src/auth/login.py", "def login(user): return verify(user)", ["src/auth/verify.py"]
        ),
        RepoFile(
            "src/auth/verify.py",
            "def verify(user): return check_password(user)",
            ["src/auth/passwords.py"],
        ),
        RepoFile("src/auth/passwords.py", "def check_password(u): return hash(u)", []),
        RepoFile("src/api/routes.py", "def route(): return login()", ["src/auth/login.py"]),
        RepoFile("src/db/models.py", "class User: pass", []),
        RepoFile("src/utils/hash.py", "def hash(x): return x", []),
        RepoFile(
            "src/tests/test_login.py", "def test_login(): assert login()", ["src/auth/login.py"]
        ),
        RepoFile("src/config/settings.py", "DEBUG=True", []),
    ]
    return files


QUERIES = [
    Query(
        "login failure password",
        ["src/auth/login.py", "src/auth/verify.py", "src/auth/passwords.py"],
    ),
    Query("route calls login", ["src/api/routes.py", "src/auth/login.py"]),
    Query("hash utility", ["src/utils/hash.py"]),
]


def keyword_score(query: str, f: RepoFile) -> float:
    q = set(query.lower().split())
    c = set(f.content.lower().split()) | set(f.path.lower().replace("/", " ").split())
    return len(q & c)


def retrieve_keyword(repo: list[RepoFile], q: Query, k: int = 3) -> list[str]:
    scored = sorted(repo, key=lambda f: keyword_score(q.text, f), reverse=True)
    return [f.path for f in scored[:k]]


def retrieve_naive_filename(repo: list[RepoFile], q: Query, k: int = 3) -> list[str]:
    # rank by filename token overlap only
    scored = sorted(
        repo,
        key=lambda f: len(set(q.text.lower().split()) & set(f.path.lower().split("/"))),
        reverse=True,
    )
    return [f.path for f in scored[:k]]


def expand_dependencies(repo: list[RepoFile], seeds: list[str], hops: int) -> list[str]:
    by_path = {f.path: f for f in repo}
    result = list(seeds)
    frontier = list(seeds)
    for _ in range(hops):
        nxt = []
        for p in frontier:
            for imp in by_path.get(p, RepoFile("", "", [])).imports:
                if imp not in result:
                    result.append(imp)
                    nxt.append(imp)
        frontier = nxt
    return result


def retrieve_dependency_aware(
    repo: list[RepoFile], q: Query, k: int = 3, hops: int = 1, seeds: int = 2
) -> list[str]:
    # seed by keyword, then expand deps
    seed_paths = retrieve_keyword(repo, q, k=seeds)
    expanded = expand_dependencies(repo, seed_paths, hops)
    # rank: seeds first, then expanded
    out = []
    for p in seed_paths + [p for p in expanded if p not in seed_paths]:
        if p not in out:
            out.append(p)
    return out[: k + hops * 2]


def recall_at_k(pred: list[str], gold: list[str], k: int) -> float:
    pred_set = set(pred[:k])
    return len(pred_set & set(gold)) / max(1, len(gold))


def mrr(pred: list[str], gold: list[str]) -> float:
    gold_set = set(gold)
    for i, p in enumerate(pred, start=1):
        if p in gold_set:
            return 1.0 / i
    return 0.0


def run_experiment() -> dict[str, Any]:
    repo = build_repo()
    methods: dict[str, Callable[[Query], list[str]]] = {
        "keyword": lambda q: retrieve_keyword(repo, q, k=3),
        "naive_filename": lambda q: retrieve_naive_filename(repo, q, k=3),
        "dep_aware_1hop": lambda q: retrieve_dependency_aware(repo, q, k=3, hops=1),
        "dep_aware_2hop": lambda q: retrieve_dependency_aware(repo, q, k=3, hops=2),
    }
    # ablation: no expansion
    methods["ablation_no_expansion"] = lambda q: retrieve_dependency_aware(repo, q, k=3, hops=0)

    results: dict[str, Any] = {}
    for name, fn in methods.items():
        recalls = []
        mrrs = []
        for q in QUERIES:
            pred = fn(q)
            recalls.append(recall_at_k(pred, q.gold, 3))
            mrrs.append(mrr(pred, q.gold))
        results[name] = {
            "recall@3": sum(recalls) / len(recalls),
            "mrr": sum(mrrs) / len(mrrs),
            "per_query": [{"query": q.text, "pred": fn(q)} for q in QUERIES],
        }
    return {"seed": SEED, "methods": results}


def main() -> None:
    res = run_experiment()
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
