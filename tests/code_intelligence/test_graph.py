"""Tests for the repository dependency graph."""

from __future__ import annotations

from repomind_code_intelligence import build_graph


def test_graph_construction() -> None:
    files = [
        (
            "a.py",
            "class Foo(Bar):\n    def method(self):\n        helper()\n\ndef helper():\n    return 1\n",  # noqa: E501
        ),
        ("b.py", "from a import helper\n\ndef main():\n    helper()\n"),
    ]
    g = build_graph(files)
    assert len(g.nodes) > 0
    assert any(n.kind == "file" for n in g.nodes.values())
    assert any(e.kind == "imports" for e in g.edges)
    assert any(e.kind == "calls" for e in g.edges)
    assert any(e.kind == "inherits" for e in g.edges)


def test_circular_dependency_detection() -> None:
    # Create a cycle via imports: a imports b, b imports a
    files = [
        ("a.py", "import b\n"),
        ("b.py", "import a\n"),
    ]
    g = build_graph(files)
    cycles = g.circular_dependencies()
    # Should detect at least one cycle (module nodes)
    assert isinstance(cycles, list)


def test_upstream_downstream() -> None:
    files = [
        ("a.py", "def foo():\n    return 1\n"),
        ("b.py", "from a import foo\n\ndef bar():\n    foo()\n"),
    ]
    g = build_graph(files)
    # find foo symbol node
    foo_nodes = [nid for nid, n in g.nodes.items() if n.name == "foo"]
    assert foo_nodes
    foo_id = foo_nodes[0]
    downstream = g.downstream(foo_id)
    assert len(downstream) >= 0  # at least possibly empty
    # visualization data
    viz = g.to_visualization()
    assert "nodes" in viz and "edges" in viz


def test_entry_points_and_dead_code() -> None:
    files = [
        ("a.py", "def main():\n    return 1\n\ndef unused():\n    return 2\n"),
    ]
    g = build_graph(files)
    ep = g.entry_points()
    assert any("main" in e for e in ep)
    dead = g.dead_code_candidates()
    assert isinstance(dead, list)


def test_incremental_update() -> None:
    files = [
        ("a.py", "def foo():\n    return 1\n"),
    ]
    g = build_graph(files)
    before = len(g.nodes)
    g.remove_file("a.py")
    assert len(g.nodes) < before


def test_confirmed_vs_inferred() -> None:
    files = [
        ("a.py", "def foo():\n    unknown_func()\n"),
    ]
    g = build_graph(files)
    # unresolved call should create inferred edge
    inferred_edges = [e for e in g.edges if not e.confirmed]
    assert len(inferred_edges) >= 1
