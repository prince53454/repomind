"use client";

import { useEffect, useMemo, useState } from "react";

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useAsync } from "@/lib/use-api";
import { api } from "@/lib/api-client";
import { useEventStream } from "@/lib/use-events";

type GraphNode = { id: string; name: string; kind: string; file_id: string | null };
type GraphEdge = {
  source: string | null;
  target: string | null;
  target_name: string | null;
  type: string;
};

type GraphData = {
  nodes: GraphNode[];
  edges: GraphEdge[];
  total_nodes: number;
  total_edges: number;
  truncated: boolean;
};

type FileInfo = { id: string; path: string; language: string | null };

function moduleOf(path: string | null): string {
  if (!path) return "unknown";
  const parts = path.split("/");
  return parts.length > 1 ? (parts[0] as string) : "(root)";
}

function detectCycles(nodes: GraphNode[], edges: GraphEdge[]): Set<string> {
  const adj = new Map<string, string[]>();
  for (const n of nodes) adj.set(n.id, []);
  for (const e of edges) {
    if (e.source && e.target && adj.has(e.source)) adj.get(e.source)!.push(e.target);
  }
  const cycleEdges = new Set<string>();
  const color = new Map<string, number>(); // 0 unvisited, 1 visiting, 2 done
  const parent = new Map<string, string | null>();

  function dfs(u: string) {
    color.set(u, 1);
    for (const v of adj.get(u) || []) {
      if (color.get(v) === 0) {
        parent.set(v, u);
        dfs(v);
      } else if (color.get(v) === 1) {
        // cycle found; mark edges along cycle
        let cur: string | null = u;
        const path = [v];
        while (cur && cur !== v) {
          path.push(cur);
          cur = parent.get(cur) ?? null;
        }
        path.push(v);
        for (let i = 0; i < path.length - 1; i += 1) {
          cycleEdges.add(`${path[i + 1]}->${path[i]}`);
        }
      }
    }
    color.set(u, 2);
  }
  for (const n of nodes) {
    if (!color.has(n.id)) {
      parent.set(n.id, null);
      dfs(n.id);
    }
  }
  return cycleEdges;
}

export function ArchitectureExplorer({ repositoryId }: { repositoryId: string }) {
  const files = useAsync<{ items: FileInfo[]; total: number }>(
    () =>
      api.repoFiles(repositoryId, { page: 1, page_size: 200 }) as Promise<{
        items: FileInfo[];
        total: number;
      }>,
    [repositoryId],
  );
  const [search, setSearch] = useState("");
  const [language, setLanguage] = useState<string>("");
  const [collapsed, setCollapsed] = useState<Set<string>>(new Set());
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [fileContent, setFileContent] = useState<{ path: string; content: string } | null>(null);
  const events = useEventStream(repositoryId);
  const liveTick = useMemo(
    () =>
      events.events.filter(
        (e) =>
          e.event_type === "file.discovered" ||
          e.event_type === "dependency.discovered" ||
          e.event_type === "repository.scan_completed",
      ).length,
    [events.events],
  );

  const graph = useAsync<GraphData>(
    () => api.graph(repositoryId, { node_limit: 500, edge_limit: 1000 }) as Promise<GraphData>,
    [repositoryId, liveTick],
  );

  const fileMap = useMemo(() => {
    const m = new Map<string, FileInfo>();
    const items = (
      files.status === "success" ? (files.data as { items: FileInfo[] }).items : []
    ) as FileInfo[];
    for (const f of items) m.set(f.id, f);
    return m;
  }, [files]);

  const languages = useMemo(() => {
    const set = new Set<string>();
    for (const f of fileMap.values()) if (f.language) set.add(f.language);
    return Array.from(set).sort();
  }, [fileMap]);

  const graphData = graph.status === "success" ? (graph.data as GraphData) : null;
  const nodes = graphData?.nodes ?? [];
  const edges = graphData?.edges ?? [];

  const cycleEdges = useMemo(() => detectCycles(nodes, edges), [nodes, edges]);

  const degree = useMemo(() => {
    const d = new Map<string, number>();
    for (const n of nodes) d.set(n.id, 0);
    for (const e of edges) {
      if (e.source) d.set(e.source, (d.get(e.source) ?? 0) + 1);
      if (e.target) d.set(e.target, (d.get(e.target) ?? 0) + 1);
    }
    return d;
  }, [nodes, edges]);

  const maxDegree = useMemo(() => Math.max(1, ...Array.from(degree.values())), [degree]);

  const filteredNodes = useMemo(() => {
    let list = nodes;
    if (search.trim()) {
      const q = search.toLowerCase();
      list = list.filter((n) => n.name.toLowerCase().includes(q));
    }
    if (language) {
      list = list.filter((n) => {
        const f = n.file_id ? fileMap.get(n.file_id) : null;
        return f?.language === language;
      });
    }
    // collapsed modules
    list = list.filter((n) => {
      const f = n.file_id ? fileMap.get(n.file_id) : null;
      const mod = moduleOf(f?.path ?? null);
      return !collapsed.has(mod);
    });
    return list;
  }, [nodes, search, language, collapsed, fileMap]);

  const filteredIds = useMemo(() => new Set(filteredNodes.map((n) => n.id)), [filteredNodes]);
  const filteredEdges = useMemo(
    () =>
      edges.filter(
        (e) => e.source && e.target && filteredIds.has(e.source) && filteredIds.has(e.target),
      ),
    [edges, filteredIds],
  );

  // group nodes by module for layout
  const modules = useMemo(() => {
    const m = new Map<string, GraphNode[]>();
    for (const n of filteredNodes) {
      const f = n.file_id ? fileMap.get(n.file_id) : null;
      const mod = moduleOf(f?.path ?? null);
      if (!m.has(mod)) m.set(mod, []);
      m.get(mod)!.push(n);
    }
    return m;
  }, [filteredNodes, fileMap]);

  // positions
  const positions = useMemo(() => {
    const pos = new Map<string, { x: number; y: number }>();
    let y = 40;
    const moduleNames = Array.from(modules.keys()).sort();
    for (const mod of moduleNames) {
      const ns = modules.get(mod)!;
      // module header space
      y += 20;
      const cols = Math.ceil(Math.sqrt(ns.length));
      ns.forEach((n, i) => {
        const col = i % cols;
        const row = Math.floor(i / cols);
        pos.set(n.id, { x: 60 + col * 140, y: y + row * 40 });
      });
      y += Math.ceil(ns.length / cols) * 40 + 40;
    }
    return pos;
  }, [modules]);

  const width = 1200;
  const height = Math.max(
    400,
    positions.size > 0 ? Math.max(...Array.from(positions.values()).map((p) => p.y)) + 60 : 400,
  );

  const selectedNode = nodes.find((n) => n.id === selectedId) ?? null;
  const selectedFile = selectedNode?.file_id ? fileMap.get(selectedNode.file_id) : null;

  const neighbors = useMemo(() => {
    if (!selectedId) return new Set<string>();
    const s = new Set<string>([selectedId]);
    for (const e of edges) {
      if (e.source === selectedId && e.target) s.add(e.target);
      if (e.target === selectedId && e.source) s.add(e.source);
    }
    return s;
  }, [selectedId, edges]);

  async function loadFileContent() {
    if (!selectedNode?.file_id || !repositoryId) return;
    try {
      const data = await api.fileContent(repositoryId, selectedNode.file_id);
      setFileContent({ path: data.path, content: data.content });
    } catch {
      setFileContent(null);
    }
  }

  useEffect(() => {
    const handle = setTimeout(() => {
      setFileContent(null);
      if (selectedNode?.file_id) loadFileContent();
    }, 0);
    return () => clearTimeout(handle);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedId]);

  const outgoing = edges.filter((e) => e.source === selectedId);
  const incoming = edges.filter((e) => e.target === selectedId);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2">
        <Input
          placeholder="Search symbols"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          className="max-w-xs"
        />
        <select
          className="rounded border border-border bg-card px-2 py-1 text-sm"
          value={language}
          onChange={(e) => setLanguage(e.target.value)}
        >
          <option value="">All languages</option>
          {languages.map((l) => (
            <option key={l} value={l}>
              {l}
            </option>
          ))}
        </select>
        <Button size="sm" variant="outline" onClick={() => setCollapsed(new Set())}>
          Expand all
        </Button>
        <Button size="sm" variant="outline" onClick={() => setCollapsed(new Set(modules.keys()))}>
          Collapse all
        </Button>
        <span className="text-xs text-muted-foreground">
          {filteredNodes.length}/{nodes.length} nodes · {filteredEdges.length}/{edges.length} edges
          {graphData?.truncated ? " (truncated)" : ""}
        </span>
      </div>

      <div className="flex flex-wrap gap-2">
        {Array.from(modules.keys())
          .sort()
          .map((mod) => (
            <button
              key={mod}
              className="rounded border border-border px-2 py-1 text-xs"
              onClick={() =>
                setCollapsed((prev) => {
                  const next = new Set(prev);
                  if (next.has(mod)) next.delete(mod);
                  else next.add(mod);
                  return next;
                })
              }
            >
              {collapsed.has(mod) ? "▶" : "▼"} {mod}
            </button>
          ))}
      </div>

      {graph.status === "loading" && <p>Loading graph…</p>}
      {graph.status === "error" && <p className="text-destructive">{graph.error}</p>}

      <Card>
        <CardContent className="p-2">
          <svg
            width="100%"
            height={height}
            viewBox={`0 0 ${width} ${height}`}
            className="rounded bg-background"
          >
            {filteredEdges.map((e, i) => {
              const s = positions.get(e.source as string);
              const t = positions.get(e.target as string);
              if (!s || !t) return null;
              const isCycle = cycleEdges.has(`${e.source}->${e.target}`);
              const isPath = selectedId && (e.source === selectedId || e.target === selectedId);
              const stroke = isCycle ? "var(--danger)" : isPath ? "var(--brand)" : "var(--border)";
              const opacity = isPath || isCycle ? 1 : 0.35;
              return (
                <line
                  key={i}
                  x1={s.x}
                  y1={s.y}
                  x2={t.x}
                  y2={t.y}
                  stroke={stroke}
                  strokeWidth={isCycle || isPath ? 2 : 1}
                  opacity={opacity}
                />
              );
            })}
            {filteredNodes.map((n) => {
              const p = positions.get(n.id);
              if (!p) return null;
              const isHigh = (degree.get(n.id) ?? 0) / maxDegree > 0.75;
              const isSelected = n.id === selectedId;
              const inNeighbors = neighbors.has(n.id);
              const fill = isSelected
                ? "var(--brand)"
                : isHigh
                  ? "var(--warning)"
                  : "var(--muted-foreground)";
              const radius = isSelected ? 8 : isHigh ? 7 : 5;
              return (
                <g key={n.id} onClick={() => setSelectedId(n.id)} style={{ cursor: "pointer" }}>
                  <circle
                    cx={p.x}
                    cy={p.y}
                    r={radius}
                    fill={fill}
                    opacity={inNeighbors ? 1 : 0.7}
                  />
                  <text x={p.x + 10} y={p.y + 4} fontSize={10} fill="currentColor">
                    {n.name.length > 24 ? `${n.name.slice(0, 24)}…` : n.name}
                  </text>
                </g>
              );
            })}
          </svg>
        </CardContent>
      </Card>

      {selectedNode && (
        <Card>
          <CardHeader>
            <CardTitle className="text-base">{selectedNode.name}</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3 text-sm">
            <p>Kind: {selectedNode.kind}</p>
            <p>File: {selectedFile?.path ?? "unknown"}</p>
            <p>Language: {selectedFile?.language ?? "unknown"}</p>
            <p>Connections: {degree.get(selectedNode.id) ?? 0}</p>

            <div className="grid gap-4 md:grid-cols-2">
              <div>
                <p className="font-medium">Outgoing dependencies</p>
                <ul className="text-xs">
                  {outgoing.length === 0 && <li>None</li>}
                  {outgoing.map((e, i) => (
                    <li key={i}>{e.target_name ?? e.target}</li>
                  ))}
                </ul>
              </div>
              <div>
                <p className="font-medium">Incoming dependencies</p>
                <ul className="text-xs">
                  {incoming.length === 0 && <li>None</li>}
                  {incoming.map((e, i) => {
                    const src = nodes.find((n) => n.id === e.source);
                    return <li key={i}>{src?.name ?? e.source}</li>;
                  })}
                </ul>
              </div>
            </div>

            {cycleEdges.size > 0 && (
              <p className="text-xs text-destructive">
                Circular dependency relationships detected in this repository.
              </p>
            )}

            {fileContent && (
              <div>
                <p className="font-medium">Source preview</p>
                <pre className="max-h-64 overflow-auto rounded bg-muted p-2 text-xs">
                  {fileContent.content}
                </pre>
              </div>
            )}
          </CardContent>
        </Card>
      )}
    </div>
  );
}
