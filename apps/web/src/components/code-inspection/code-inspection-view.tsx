/* eslint-disable @typescript-eslint/no-explicit-any */
"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import Editor, { DiffEditor } from "@monaco-editor/react";
import { api } from "@/lib/api-client";

type FileContent = {
  id: string;
  path: string;
  language: string | null;
  content: string;
  truncated: boolean;
};

type Tab = {
  id: string;
  fileId: string;
  path: string;
  language: string | null;
  content: string;
  original: string;
};

function languageToMonaco(language: string | null): string {
  if (!language) return "plaintext";
  const map: Record<string, string> = {
    python: "python",
    javascript: "javascript",
    typescript: "typescript",
    tsx: "typescript",
    jsx: "javascript",
    json: "json",
    markdown: "markdown",
    html: "html",
    css: "css",
    yaml: "yaml",
    yml: "yaml",
    sql: "sql",
    go: "go",
    rust: "rust",
    java: "java",
    c: "c",
    cpp: "cpp",
  };
  return map[language.toLowerCase()] ?? "plaintext";
}

export function CodeInspectionView() {
  const [orgId, setOrgId] = useState<string | null>(null);
  const [workspaceId, setWorkspaceId] = useState<string | null>(null);
  const [repoId, setRepoId] = useState<string | null>(null);

  const [orgs, setOrgs] = useState<any[]>([]);
  const [workspaces, setWorkspaces] = useState<any[]>([]);
  const [repos, setRepos] = useState<any[]>([]);

  const [files, setFiles] = useState<any[]>([]);
  const [fileQuery, setFileQuery] = useState("");
  const [tabs, setTabs] = useState<Tab[]>([]);
  const [activeTabId, setActiveTabId] = useState<string | null>(null);
  const [gotoLine, setGotoLine] = useState("");
  const [aiResult, setAiResult] = useState<string>("");
  const [aiLoading, setAiLoading] = useState(false);
  const [proposedCode, setProposedCode] = useState<string>("");
  const [showDiff, setShowDiff] = useState(false);
  const [diagnostics, setDiagnostics] = useState<any[]>([]);
  const [testRuns, setTestRuns] = useState<any[]>([]);
  const [graph, setGraph] = useState<any>(null);
  const [selectedCode, setSelectedCode] = useState("");
  const editorRef = useRef<any>(null);

  useEffect(() => {
    api
      .organizations()
      .then((data) => setOrgs(Array.isArray(data) ? data : []))
      .catch(() => setOrgs([]));
  }, []);

  useEffect(() => {
    if (!orgId) return;
    api
      .workspaces(orgId)
      .then((data) => setWorkspaces(Array.isArray(data) ? data : []))
      .catch(() => setWorkspaces([]));
  }, [orgId]);

  useEffect(() => {
    if (!orgId || !workspaceId) return;
    api
      .repositories(orgId, workspaceId)
      .then((data) => setRepos(Array.isArray(data) ? data : []))
      .catch(() => setRepos([]));
  }, [orgId, workspaceId]);

  useEffect(() => {
    if (!repoId) return;
    api
      .repoFiles(repoId, { query: fileQuery || undefined, page_size: 100 })
      .then((data: any) => {
        setFiles(Array.isArray(data?.items) ? data.items : []);
      })
      .catch(() => setFiles([]));
  }, [repoId, fileQuery]);

  useEffect(() => {
    if (!repoId) return;
    api
      .securityFindings(orgId ?? "", repoId)
      .then((data) => setDiagnostics(Array.isArray(data) ? data : []))
      .catch(() => setDiagnostics([]));
    api
      .testRuns(orgId ?? "", repoId)
      .then((data) => setTestRuns(Array.isArray(data) ? data : []))
      .catch(() => setTestRuns([]));
    api
      .graph(repoId)
      .then((data) => setGraph(data))
      .catch(() => setGraph(null));
  }, [repoId, orgId]);

  const activeTab = tabs.find((t) => t.id === activeTabId) ?? null;

  async function openFile(file: any) {
    if (!repoId) return;
    const existing = tabs.find((t) => t.fileId === file.id);
    if (existing) {
      setActiveTabId(existing.id);
      return;
    }
    const content = (await api.fileContent(repoId, file.id)) as FileContent;
    const tab: Tab = {
      // eslint-disable-next-line
      id: `${file.id}-${Date.now()}`,
      fileId: file.id,
      path: content.path,
      language: content.language,
      content: content.content,
      original: content.content,
    };
    setTabs((prev) => [...prev, tab]);
    setActiveTabId(tab.id);
  }

  function closeTab(id: string) {
    setTabs((prev) => prev.filter((t) => t.id !== id));
    if (activeTabId === id) {
      const remaining = tabs.filter((t) => t.id !== id);
      setActiveTabId(remaining.length ? (remaining[remaining.length - 1]?.id ?? null) : null);
    }
  }

  function updateTabContent(value: string | undefined) {
    if (!activeTabId) return;
    setTabs((prev) => prev.map((t) => (t.id === activeTabId ? { ...t, content: value ?? "" } : t)));
  }

  function handleGotoLine() {
    const line = Number(gotoLine);
    if (!line || !editorRef.current) return;
    editorRef.current.revealLineInCenter(line);
    editorRef.current.setPosition({ lineNumber: line, column: 1 });
    editorRef.current.focus();
  }

  async function runAiAction(action: string) {
    if (!orgId || !repoId || !activeTab) return;
    setAiLoading(true);
    setAiResult("");
    try {
      const code = selectedCode || activeTab.content.slice(0, 4000);
      const query = `${action}: ${code}\nFile: ${activeTab.path}`;
      const run = await api.createAgentRun(orgId, {
        agent_name: "retrieval-analyst",
        repository_id: repoId,
        query,
      });
      let detail: any = run;
      for (let i = 0; i < 20; i++) {
        await new Promise((r) => setTimeout(r, 1000));
        detail = await api.agentRun(run.id);
        if (detail?.status === "completed" || detail?.status === "failed") break;
      }
      const output =
        detail?.result ?? detail?.output ?? detail?.summary ?? JSON.stringify(detail, null, 2);
      setAiResult(String(output));
      if (action.toLowerCase().includes("refactor") || action.toLowerCase().includes("patch")) {
        setProposedCode(String(output));
        setShowDiff(true);
      }
    } catch (err) {
      setAiResult(err instanceof Error ? err.message : "AI action failed.");
    } finally {
      setAiLoading(false);
    }
  }

  function findCallers() {
    if (!activeTab || !graph) return;
    const nodes = (graph.nodes ?? []).filter((n: any) => n.file_id === activeTab.fileId);
    const nodeIds = new Set(nodes.map((n: any) => n.id));
    const edges = (graph.edges ?? []).filter((e: any) => nodeIds.has(e.target));
    const names = edges.map((e: any) => `${e.type}: ${e.target_name ?? e.source}`).join("\n");
    setAiResult(names || "No callers found.");
  }

  function findDependencies() {
    if (!activeTab || !graph) return;
    const nodes = (graph.nodes ?? []).filter((n: any) => n.file_id === activeTab.fileId);
    const nodeIds = new Set(nodes.map((n: any) => n.id));
    const edges = (graph.edges ?? []).filter((e: any) => nodeIds.has(e.source));
    const names = edges.map((e: any) => `${e.type}: ${e.target_name ?? e.target}`).join("\n");
    setAiResult(names || "No dependencies found.");
  }

  async function downloadRepository() {
    if (!orgId || !repoId) return;
    try {
      const response = await api.downloadRepository(orgId, repoId);
      const blob = await response.blob();
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = "repaired-repository.zip";
      anchor.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      alert(err instanceof Error ? err.message : "Download failed.");
    }
  }

  async function publishRepository() {
    if (!orgId || !repoId) return;
    const target = window.prompt("GitHub owner/repo (for example: octocat/hello)");
    if (!target || !target.includes("/")) return;
    const [owner, repo] = target.split("/");
    try {
      await api.createApproval(orgId, {
        action_type: "publish_to_github",
        title: "Publish repository to GitHub",
        repository_id: repoId,
      });
      const result = await api.publishToGitHub(orgId, repoId, {
        owner,
        repo,
      });
      alert(`Published: ${result.pull_request_url || "done"}`);
    } catch (err) {
      alert(
        err instanceof Error
          ? err.message
          : "Publish failed. Approve the request in Mission Control first.",
      );
    }
  }

  const editorLanguage = languageToMonaco(activeTab?.language ?? null);

  return (
    <div className="flex h-[calc(100vh-4rem)] flex-col gap-3 p-4">
      <div className="flex flex-wrap items-center gap-2">
        <select
          className="rounded border border-border bg-background px-2 py-1 text-sm"
          value={orgId ?? ""}
          onChange={(e) => setOrgId(e.target.value || null)}
        >
          <option value="">Organization</option>
          {orgs.map((o) => (
            <option key={o.id} value={o.id}>
              {o.name}
            </option>
          ))}
        </select>
        <select
          className="rounded border border-border bg-background px-2 py-1 text-sm"
          value={workspaceId ?? ""}
          onChange={(e) => setWorkspaceId(e.target.value || null)}
        >
          <option value="">Workspace</option>
          {workspaces.map((w) => (
            <option key={w.id} value={w.id}>
              {w.name}
            </option>
          ))}
        </select>
        <select
          className="rounded border border-border bg-background px-2 py-1 text-sm"
          value={repoId ?? ""}
          onChange={(e) => setRepoId(e.target.value || null)}
        >
          <option value="">Repository</option>
          {repos.map((r) => (
            <option key={r.id} value={r.id}>
              {r.name}
            </option>
          ))}
        </select>
        <input
          className="rounded border border-border bg-background px-2 py-1 text-sm"
          placeholder="Go to line"
          value={gotoLine}
          onChange={(e) => setGotoLine(e.target.value)}
        />
        <button className="rounded border border-border px-2 py-1 text-sm" onClick={handleGotoLine}>
          Go
        </button>
        <button
          className="rounded border border-border px-2 py-1 text-sm"
          onClick={() => setShowDiff((v) => !v)}
        >
          {showDiff ? "Editor" : "Diff"}
        </button>
        <button
          className="rounded border border-border px-2 py-1 text-sm"
          onClick={downloadRepository}
          disabled={!repoId}
        >
          Download repaired repo
        </button>
        <button
          className="rounded border border-border px-2 py-1 text-sm"
          onClick={publishRepository}
          disabled={!repoId}
        >
          Publish changes to GitHub
        </button>
      </div>

      <div className="flex min-h-0 flex-1 gap-3">
        <aside className="w-64 overflow-auto rounded border border-border bg-card p-2">
          <input
            className="mb-2 w-full rounded border border-border bg-background px-2 py-1 text-xs"
            placeholder="Search files"
            value={fileQuery}
            onChange={(e) => setFileQuery(e.target.value)}
          />
          <div className="space-y-1">
            {files.map((f) => (
              <button
                key={f.id}
                className="block w-full truncate rounded px-2 py-1 text-left text-xs hover:bg-muted"
                onClick={() => openFile(f)}
                title={f.path}
              >
                {f.path}
              </button>
            ))}
          </div>
        </aside>

        <main className="flex min-w-0 flex-1 flex-col rounded border border-border bg-card">
          <div className="flex flex-wrap gap-1 border-b border-border p-1">
            {tabs.map((t) => (
              <div
                key={t.id}
                className="flex items-center gap-1 rounded bg-muted px-2 py-1 text-xs"
              >
                <button
                  onClick={() => setActiveTabId(t.id)}
                  className={activeTabId === t.id ? "font-semibold" : ""}
                >
                  {t.path.split("/").pop()}
                </button>
                <button onClick={() => closeTab(t.id)} className="text-muted-foreground">
                  ×
                </button>
              </div>
            ))}
          </div>
          <div className="min-h-0 flex-1">
            {showDiff && activeTab ? (
              <DiffEditor
                height="100%"
                language={editorLanguage}
                original={activeTab.original}
                modified={proposedCode || activeTab.content}
                options={{ readOnly: true }}
              />
            ) : activeTab ? (
              <Editor
                height="100%"
                language={editorLanguage}
                value={activeTab.content}
                onChange={updateTabContent}
                onMount={(editor) => {
                  editorRef.current = editor;
                  editor.onDidChangeCursorSelection(() => {
                    const sel = editor.getSelection();
                    if (!sel) return;
                    const model = editor.getModel();
                    if (!model) return;
                    setSelectedCode(model.getValueInRange(sel));
                  });
                }}
                options={{ minimap: { enabled: true }, automaticLayout: true }}
              />
            ) : (
              <div className="flex h-full items-center justify-center text-sm text-muted-foreground">
                Open a file from the explorer.
              </div>
            )}
          </div>
        </main>

        <aside className="w-80 overflow-auto rounded border border-border bg-card p-2 text-xs">
          <h3 className="mb-2 font-semibold">AI actions</h3>
          <div className="flex flex-wrap gap-1">
            {[
              "Explain selected code",
              "Find callers",
              "Find dependencies",
              "Identify possible bugs",
              "Suggest refactoring",
              "Generate tests",
              "Explain proposed changes",
            ].map((action) => (
              <button
                key={action}
                className="rounded border border-border px-2 py-1"
                disabled={aiLoading || !activeTab}
                onClick={() => {
                  if (action === "Find callers") findCallers();
                  else if (action === "Find dependencies") findDependencies();
                  else runAiAction(action);
                }}
              >
                {action}
              </button>
            ))}
          </div>
          {aiLoading && <p className="mt-2">Working...</p>}
          {aiResult && (
            <pre className="mt-2 whitespace-pre-wrap rounded bg-muted p-2">{aiResult}</pre>
          )}

          <h3 className="mt-4 mb-2 font-semibold">Diagnostics</h3>
          <div className="space-y-1">
            {diagnostics.length === 0 && (
              <p className="text-muted-foreground">No security findings.</p>
            )}
            {diagnostics.slice(0, 10).map((d: any, i: number) => (
              <div key={i} className="rounded bg-muted p-1">
                {d.severity ?? "info"}: {d.title ?? d.message ?? "finding"}
              </div>
            ))}
          </div>

          <h3 className="mt-4 mb-2 font-semibold">Test results</h3>
          <div className="space-y-1">
            {testRuns.length === 0 && <p className="text-muted-foreground">No test runs.</p>}
            {testRuns.slice(0, 5).map((t: any, i: number) => (
              <div key={i} className="rounded bg-muted p-1">
                {t.status ?? "unknown"} {t.summary ?? ""}
              </div>
            ))}
          </div>

          <h3 className="mt-4 mb-2 font-semibold">Investigation references</h3>
          <p className="text-muted-foreground">
            Use the investigation room for evidence-backed issues.
          </p>
        </aside>
      </div>
    </div>
  );
}
