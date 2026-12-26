"""Repository dependency graph."""

from __future__ import annotations

from collections import defaultdict, deque
from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any

from .extractors import extract_file


@dataclass
class GraphNode:
    id: str
    kind: str  # file, module, class, function, method, variable
    name: str
    file_path: str | None = None
    language: str | None = None
    confirmed: bool = True
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class GraphEdge:
    source: str
    target: str
    kind: str  # imports, calls, inherits, references, contains
    confirmed: bool = True
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class DependencyGraph:
    nodes: dict[str, GraphNode] = field(default_factory=dict)
    edges: list[GraphEdge] = field(default_factory=list)
    _adj_out: dict[str, list[GraphEdge]] = field(default_factory=lambda: defaultdict(list))
    _adj_in: dict[str, list[GraphEdge]] = field(default_factory=lambda: defaultdict(list))

    def add_node(self, node: GraphNode) -> None:
        self.nodes[node.id] = node

    def add_edge(self, edge: GraphEdge) -> None:
        self.edges.append(edge)
        self._adj_out[edge.source].append(edge)
        self._adj_in[edge.target].append(edge)

    def remove_file(self, file_path: str) -> None:
        # Remove nodes belonging to file and edges touching them.
        to_remove_nodes = [nid for nid, n in self.nodes.items() if n.file_path == file_path]
        to_remove_set = set(to_remove_nodes)
        for nid in to_remove_nodes:
            del self.nodes[nid]
        new_edges = [
            e for e in self.edges if e.source not in to_remove_set and e.target not in to_remove_set
        ]
        # rebuild adjacency
        self.edges = new_edges
        self._adj_out = defaultdict(list)
        self._adj_in = defaultdict(list)
        for e in self.edges:
            self._adj_out[e.source].append(e)
            self._adj_in[e.target].append(e)

    def upstream(self, node_id: str, edge_kinds: set[str] | None = None) -> set[str]:
        """Nodes that node_id depends on (outgoing)."""
        result: set[str] = set()
        queue: deque[str] = deque([node_id])
        visited: set[str] = {node_id}
        while queue:
            cur = queue.popleft()
            for e in self._adj_out.get(cur, []):
                if edge_kinds and e.kind not in edge_kinds:
                    continue
                if e.target not in visited:
                    visited.add(e.target)
                    result.add(e.target)
                    queue.append(e.target)
        return result

    def downstream(self, node_id: str, edge_kinds: set[str] | None = None) -> set[str]:
        """Nodes that depend on node_id (incoming)."""
        result: set[str] = set()
        queue: deque[str] = deque([node_id])
        visited: set[str] = {node_id}
        while queue:
            cur = queue.popleft()
            for e in self._adj_in.get(cur, []):
                if edge_kinds and e.kind not in edge_kinds:
                    continue
                if e.source not in visited:
                    visited.add(e.source)
                    result.add(e.source)
                    queue.append(e.source)
        return result

    def circular_dependencies(self) -> list[list[str]]:
        """Detect cycles in the graph (file/module level by default all nodes)."""
        WHITE, GRAY, BLACK = 0, 1, 2
        color: dict[str, int] = {n: WHITE for n in self.nodes}
        parent: dict[str, str | None] = {n: None for n in self.nodes}
        cycles: list[list[str]] = []

        def dfs(start: str) -> None:
            stack = [(start, iter(self._adj_out.get(start, [])))]
            color[start] = GRAY
            while stack:
                node, it = stack[-1]
                advanced = False
                for e in it:
                    tgt = e.target
                    if tgt not in self.nodes:
                        continue
                    if color.get(tgt, WHITE) == WHITE:
                        color[tgt] = GRAY
                        parent[tgt] = node
                        stack.append((tgt, iter(self._adj_out.get(tgt, []))))
                        advanced = True
                        break
                    elif color.get(tgt, WHITE) == GRAY:
                        # cycle found
                        cycle = [tgt]
                        cur = node
                        while cur is not None and cur != tgt:
                            cycle.append(cur)
                            cur = parent.get(cur)  # type: ignore[assignment]
                        cycle.append(tgt)
                        cycle.reverse()
                        cycles.append(cycle)
                if not advanced:
                    color[node] = BLACK
                    stack.pop()

        for n in list(self.nodes.keys()):
            if color.get(n, WHITE) == WHITE:
                dfs(n)
        # deduplicate cycles
        unique = []
        seen = set()
        for c in cycles:
            key = tuple(sorted(c))
            if key not in seen:
                seen.add(key)
                unique.append(c)
        return unique

    def entry_points(self) -> list[str]:
        candidates: list[str] = []
        for nid, node in self.nodes.items():
            if node.kind in {"function", "method"} and node.name in {
                "main",
                "__main__",
                "app",
                "run",
            }:
                candidates.append(nid)
            # files with no incoming imports
        for nid, node in self.nodes.items():
            if node.kind == "file":
                incoming = [e for e in self._adj_in.get(nid, []) if e.kind == "imports"]
                if not incoming:
                    candidates.append(nid)
        return sorted(set(candidates))

    def dead_code_candidates(self) -> list[str]:
        """Symbols with no incoming calls/references and not entry points."""
        ep = set(self.entry_points())
        result = []
        for nid, node in self.nodes.items():
            if node.kind not in {"function", "method", "class"}:
                continue
            if nid in ep:
                continue
            incoming = [
                e for e in self._adj_in.get(nid, []) if e.kind in {"calls", "references", "imports"}
            ]
            if not incoming:
                result.append(nid)
        return sorted(result)

    def to_visualization(self) -> dict[str, Any]:
        return {
            "nodes": [
                {
                    "id": n.id,
                    "label": n.name,
                    "type": n.kind,
                    "file": n.file_path,
                    "confirmed": n.confirmed,
                }
                for n in self.nodes.values()
            ],
            "edges": [
                {"source": e.source, "target": e.target, "type": e.kind, "confirmed": e.confirmed}
                for e in self.edges
            ],
        }

    def to_dict(self) -> dict[str, Any]:
        return {
            "nodes": {
                nid: {"kind": n.kind, "name": n.name, "file": n.file_path, "confirmed": n.confirmed}
                for nid, n in self.nodes.items()
            },
            "edges": [
                {"source": e.source, "target": e.target, "kind": e.kind, "confirmed": e.confirmed}
                for e in self.edges
            ],
        }


CallRecord = tuple[str, str, str, bool]


def build_graph(files: Iterable[tuple[str, str | bytes]]) -> DependencyGraph:
    """Build a dependency graph from (path, source) pairs.

    Files are read lazily and source text and parse results are dropped after
    each file, so very large repositories stay inside a bounded memory budget.
    Only compact symbol/call records are kept for the resolution pass.
    """
    graph = DependencyGraph()
    call_records: list[CallRecord] = []
    inheritance_records: list[tuple[str, str]] = []
    # path -> local symbol name -> qualified name
    file_symbol_names: dict[str, dict[str, str]] = {}
    # symbol name -> (path, qualified name, kind)
    global_symbols: dict[str, tuple[str, str, str]] = {}
    classes_by_name: dict[str, str] = {}
    for path, source in files:
        # One pathological or generated file must never fail the whole repository.
        try:
            result = extract_file(path, source)
        except Exception:
            continue
        if result is None:
            continue
        # file node
        file_id = f"file:{path}"
        graph.add_node(
            GraphNode(id=file_id, kind="file", name=path, file_path=path, language=result.language)
        )
        # module node (directory-ish) - use file stem as module
        module_name = path.replace("\\", "/").rsplit("/", 1)[-1]
        module_id = f"module:{path}"
        graph.add_node(
            GraphNode(
                id=module_id,
                kind="module",
                name=module_name,
                file_path=path,
                language=result.language,
            )
        )
        graph.add_edge(GraphEdge(source=file_id, target=module_id, kind="contains", confirmed=True))

        local_names = file_symbol_names.setdefault(path, {})
        for sym in result.symbols:
            sym_id = f"symbol:{path}:{sym.qualified_name}"
            graph.add_node(
                GraphNode(
                    id=sym_id,
                    kind=sym.kind,
                    name=sym.name,
                    file_path=path,
                    language=result.language,
                    confirmed=True,
                    metadata={"range": (sym.range.start_line, sym.range.end_line)},
                )
            )
            graph.add_edge(
                GraphEdge(source=module_id, target=sym_id, kind="contains", confirmed=True)
            )
            local_names.setdefault(sym.name, sym.qualified_name)
            global_symbols.setdefault(sym.name, (path, sym.qualified_name, sym.kind))
            if sym.kind in {"class", "type", "struct"}:
                classes_by_name.setdefault(sym.name, sym_id)

        # imports
        for imp in result.imports:
            # target module node may not exist; create inferred file/module node
            target_name = imp.module if imp.module else (imp.names[0] if imp.names else "")
            if not target_name:
                continue
            target_id = f"module:{target_name}"
            if target_id not in graph.nodes:
                graph.add_node(
                    GraphNode(id=target_id, kind="module", name=target_name, confirmed=False)
                )
            graph.add_edge(
                GraphEdge(source=module_id, target=target_id, kind="imports", confirmed=True)
            )

        for call in result.calls:
            call_records.append((path, call.caller, call.callee, call.resolved))

        source_text = (
            source.decode("utf-8", errors="replace")
            if isinstance(source, (bytes, bytearray))
            else str(source)
        )
        _collect_inheritance_records(path, source_text, graph, inheritance_records)

    # Resolve calls after all symbols are indexed.
    for path, caller, callee, resolved in call_records:
        caller_id = f"symbol:{path}:{caller}"
        local_qname = file_symbol_names.get(path, {}).get(callee)
        callee_path: str | None
        callee_qname: str | None
        callee_kind: str | None
        if local_qname is not None:
            callee_path = path
            callee_qname = local_qname
            callee_kind = None
        else:
            resolved_symbol = global_symbols.get(callee)
            if resolved_symbol is not None:
                callee_path, callee_qname, callee_kind = resolved_symbol
            else:
                callee_path, callee_qname, callee_kind = None, None, None
        if callee_qname is not None and callee_path is not None:
            callee_id = f"symbol:{callee_path}:{callee_qname}"
            if callee_id in graph.nodes:
                graph.add_edge(
                    GraphEdge(
                        source=caller_id,
                        target=callee_id,
                        kind="calls",
                        confirmed=resolved,
                    )
                )
            else:
                graph.add_node(
                    GraphNode(
                        id=callee_id,
                        kind=callee_kind or "function",
                        name=callee,
                        file_path=callee_path,
                        confirmed=False,
                    )
                )
                graph.add_edge(
                    GraphEdge(source=caller_id, target=callee_id, kind="calls", confirmed=False)
                )
        else:
            # unresolved call -> inferred node
            callee_id = f"symbol:unresolved:{callee}"
            if callee_id not in graph.nodes:
                graph.add_node(
                    GraphNode(id=callee_id, kind="function", name=callee, confirmed=False)
                )
            graph.add_edge(
                GraphEdge(source=caller_id, target=callee_id, kind="calls", confirmed=False)
            )

    # Inheritance detection using the prebuilt class index.
    for src_id, parent in inheritance_records:
        tgt_id = classes_by_name.get(parent)
        if tgt_id is None:
            tgt_id = f"symbol:unresolved:{parent}"
            if tgt_id not in graph.nodes:
                graph.add_node(GraphNode(id=tgt_id, kind="class", name=parent, confirmed=False))
        graph.add_edge(GraphEdge(source=src_id, target=tgt_id, kind="inherits", confirmed=True))

    return graph


def _collect_inheritance_records(
    path: str,
    source: str,
    graph: DependencyGraph,
    records: list[tuple[str, str]],
) -> None:
    import re

    # Python: class Foo(Bar, Baz):
    for m in re.finditer(r"class\s+(\w+)\s*\(([^)]*)\)", source):
        src_id = f"symbol:{path}:{m.group(1)}"
        if src_id not in graph.nodes:
            continue
        for parent in [p.strip() for p in m.group(2).split(",") if p.strip()]:
            records.append((src_id, parent))

    # JS/TS/Java: class Foo extends Bar
    for m in re.finditer(r"class\s+(\w+)\s+extends\s+(\w+)", source):
        src_id = f"symbol:{path}:{m.group(1)}"
        if src_id in graph.nodes:
            records.append((src_id, m.group(2)))

    # C++: class Foo : public Bar
    for m in re.finditer(r"class\s+(\w+)\s*:\s*(?:public|private|protected)?\s*(\w+)", source):
        src_id = f"symbol:{path}:{m.group(1)}"
        if src_id in graph.nodes:
            records.append((src_id, m.group(2)))


def _inheritance_target(
    parent: str, graph: DependencyGraph, classes_by_name: dict[str, str] | None
) -> str:
    if classes_by_name is not None:
        tgt_id = classes_by_name.get(parent)
        if tgt_id is not None:
            return tgt_id
    else:
        for nid, node in graph.nodes.items():
            if node.kind in {"class", "type", "struct"} and node.name == parent:
                return nid
    tgt_id = f"symbol:unresolved:{parent}"
    if tgt_id not in graph.nodes:
        graph.add_node(GraphNode(id=tgt_id, kind="class", name=parent, confirmed=False))
    return tgt_id


def _detect_inheritance(
    path: str,
    source: str,
    graph: DependencyGraph,
    classes_by_name: dict[str, str] | None = None,
) -> None:
    import re

    # Python: class Foo(Bar, Baz):
    for m in re.finditer(r"class\s+(\w+)\s*\(([^)]*)\)", source):
        child = m.group(1)
        src_id = f"symbol:{path}:{child}"
        if src_id not in graph.nodes:
            continue
        for parent in [p.strip() for p in m.group(2).split(",") if p.strip()]:
            tgt_id = _inheritance_target(parent, graph, classes_by_name)
            graph.add_edge(GraphEdge(source=src_id, target=tgt_id, kind="inherits", confirmed=True))

    # JS/TS/Java: class Foo extends Bar
    for m in re.finditer(r"class\s+(\w+)\s+extends\s+(\w+)", source):
        child = m.group(1)
        parent = m.group(2)
        src_id = f"symbol:{path}:{child}"
        if src_id not in graph.nodes:
            continue
        tgt_id = _inheritance_target(parent, graph, classes_by_name)
        graph.add_edge(GraphEdge(source=src_id, target=tgt_id, kind="inherits", confirmed=True))

    # C++: class Foo : public Bar
    for m in re.finditer(r"class\s+(\w+)\s*:\s*(?:public|private|protected)?\s*(\w+)", source):
        child = m.group(1)
        parent = m.group(2)
        src_id = f"symbol:{path}:{child}"
        if src_id not in graph.nodes:
            continue
        tgt_id = _inheritance_target(parent, graph, classes_by_name)
        graph.add_edge(GraphEdge(source=src_id, target=tgt_id, kind="inherits", confirmed=True))


def build_graph_from_directory(root: str) -> DependencyGraph:
    from pathlib import Path

    from .languages import detect_language

    files: list[tuple[str, str | bytes]] = []
    for path in Path(root).rglob("*"):
        if path.is_file() and detect_language(path) is not None:
            try:
                files.append((str(path), path.read_bytes()))
            except OSError:
                continue
    return build_graph(files)
