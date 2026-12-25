"""Tests for hybrid retrieval."""

from __future__ import annotations

from repomind_retrieval import (
    HybridSearcher,
    chunk_repository,
    evaluate,
    recall_at_k,
)


def test_chunking_and_search() -> None:
    files = [("a.py", "def foo():\n    return bar()\n\ndef bar():\n    return 1\n")]
    chunks = chunk_repository(files, repository_id="r1", commit_sha="abc")
    assert len(chunks) == 2
    assert all(c.content_hash for c in chunks)
    searcher = HybridSearcher()
    searcher.index(chunks)
    res = searcher.search("bar", top_k=2)
    assert len(res) >= 1
    assert res[0].chunk.symbol_name == "bar"


def test_metadata_filtering() -> None:
    files = [("a.py", "def foo():\n    return 1\n"), ("b.js", "function bar() { return 2; }\n")]
    chunks = chunk_repository(files)
    searcher = HybridSearcher()
    searcher.index(chunks)
    res = searcher.search("return", top_k=5, filters={"language": "python"})
    assert all(r.chunk.language == "python" for r in res)


def test_deduplication() -> None:
    files = [("a.py", "def foo():\n    return 1\n")]
    chunks = chunk_repository(files)
    # duplicate
    chunks = chunks + chunks
    searcher = HybridSearcher()
    searcher.index(chunks)
    res = searcher.search("foo", top_k=5)
    # dedup by content hash
    hashes = {r.chunk.content_hash for r in res}
    assert len(hashes) == len(res)


def test_benchmark_metrics() -> None:
    # lexical vs hybrid comparison harness
    relevant = {"bar"}
    retrieved = ["foo", "bar"]
    assert recall_at_k(relevant, retrieved, 2) == 1.0
    from repomind_retrieval import mrr, ndcg_at_k

    assert mrr(relevant, retrieved) == 0.5
    assert ndcg_at_k(relevant, retrieved, 2) > 0
    results = evaluate([("q", relevant)], {"q": retrieved}, k=2)
    assert "recall_at_k" in results


def test_long_query_focuses_on_rare_terms() -> None:
    files = [
        ("rare.py", "def widget_factory():\n    return 'rare'\n"),
        ("common.py", "def common_helper():\n    return 'common'\n"),
    ]
    chunks = chunk_repository(files)
    searcher = HybridSearcher()
    searcher.index(chunks)
    filler = " ".join(f"word{i}" for i in range(60))
    query = f"Issue report: {filler} breaks widget_factory when the module is imported"
    results = searcher.search(query, top_k=2)
    assert results
    assert results[0].chunk.file_path == "rare.py"


def test_org_isolation_filter() -> None:
    files = [("a.py", "def foo():\n    return 1\n")]
    chunks = chunk_repository(files, repository_id="r1")
    chunks2 = chunk_repository(files, repository_id="r2")
    all_chunks = chunks + chunks2
    searcher = HybridSearcher()
    searcher.index(all_chunks)
    res = searcher.search("foo", top_k=5, filters={"repository_id": "r1"})
    assert all(r.chunk.repository_id == "r1" for r in res)
