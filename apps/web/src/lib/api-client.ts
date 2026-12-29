/* eslint-disable @typescript-eslint/no-explicit-any */
import { apiUrl, getCsrfToken, setCsrfToken } from "./api";

let accessToken: string | null = null;
let refreshPromise: Promise<string | null> | null = null;

export function setAccessToken(token: string | null): void {
  accessToken = token;
}

export function getAccessToken(): string | null {
  return accessToken;
}

export async function refreshSession(): Promise<string | null> {
  if (!refreshPromise) {
    refreshPromise = (async () => {
      try {
        const headers: Record<string, string> = {};
        const csrf = getCsrfToken();
        if (csrf) {
          headers["X-CSRF-Token"] = csrf;
        }
        const response = await fetch(apiUrl("/api/v1/auth/refresh"), {
          method: "POST",
          headers,
          credentials: "include",
        });
        if (!response.ok) {
          return null;
        }
        const data = (await response.json()) as { access_token?: string; csrf_token?: string };
        accessToken = data.access_token ?? null;
        if (data.csrf_token) setCsrfToken(data.csrf_token);
        return accessToken;
      } catch {
        return null;
      } finally {
        refreshPromise = null;
      }
    })();
  }
  return refreshPromise;
}

export class ApiError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

async function readErrorMessage(response: Response): Promise<string> {
  try {
    const data = (await response.json()) as {
      detail?: unknown;
      message?: unknown;
      error?: { message?: unknown };
    };
    if (typeof data.detail === "string") return data.detail;
    if (Array.isArray(data.detail)) {
      const parts = data.detail
        .map((item) => {
          if (item && typeof item === "object" && "msg" in item) {
            const msg = (item as { msg?: unknown }).msg;
            return typeof msg === "string" ? msg : "";
          }
          return "";
        })
        .filter(Boolean);
      if (parts.length > 0) return parts.join("; ");
    }
    if (typeof data.message === "string") return data.message;
    if (data.error && typeof data.error.message === "string") return data.error.message;
  } catch {
    // fall through to the status code
  }
  return `HTTP ${response.status}`;
}

export async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const doFetch = (token: string | null) => {
    const headers: Record<string, string> = {
      ...(init?.body && !(init.body instanceof FormData || init.body instanceof Blob)
        ? { "Content-Type": "application/json" }
        : {}),
      ...((init?.headers as Record<string, string> | undefined) ?? {}),
    };
    if (token) {
      headers.Authorization = "Bearer " + token;
    }
    const method = (init?.method ?? "GET").toUpperCase();
    const csrf = getCsrfToken();
    if (csrf && !["GET", "HEAD", "OPTIONS"].includes(method)) {
      headers["X-CSRF-Token"] = csrf;
    }
    return fetch(apiUrl(path), { ...init, headers, credentials: "include" });
  };

  let token = accessToken;
  if (!token) {
    token = await refreshSession();
  }
  let response = await doFetch(token);
  if (response.status === 401 && token) {
    token = await refreshSession();
    if (token) {
      response = await doFetch(token);
    }
  }
  if (!response.ok) {
    throw new ApiError(response.status, await readErrorMessage(response));
  }
  return response.json() as Promise<T>;
}

function queryString(params: Record<string, string | number | boolean | undefined | null>): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== null && value !== "") {
      search.set(key, String(value));
    }
  }
  const text = search.toString();
  return text ? `?${text}` : "";
}

export type Organization = { id: string; name: string; slug: string; role: string };
export type Workspace = { id: string; name: string; slug: string };
export type Repository = {
  id: string;
  name: string;
  default_branch: string;
  workspace_id: string;
};
export type SymbolSummary = {
  id: string;
  repository_id: string;
  file_id: string | null;
  name: string;
  kind: string;
  signature: string | null;
  start_line: number | null;
  end_line: number | null;
};

export type IngestionJob = {
  id: string;
  repository_id: string;
  organization_id: string;
  branch: string;
  commit_sha: string | null;
  status: string;
  file_count: number;
  supported_languages: Record<string, number>;
  error_message: string | null;
  attempt: number;
  created_at: string | null;
  started_at: string | null;
  finished_at: string | null;
};

export type JobSummary = {
  id: string;
  branch: string;
  status: string;
  commit_sha: string | null;
  file_count: number;
  error_message: string | null;
  attempt: number;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
};

export type RepositoryOverview = {
  id: string;
  name: string;
  default_branch: string;
  clone_url: string | null;
  workspace_id: string;
  workspace_name: string;
  organization_id: string;
  organization_name: string;
  created_at: string;
  files: number;
  symbols: number;
  dependencies: number;
  chunks: number;
  commits: number;
  languages: Record<string, number>;
  symbol_kinds: Record<string, number>;
  dependency_types: Record<string, number>;
  latest_job: JobSummary | null;
  jobs: JobSummary[];
  recent_commits: {
    sha: string;
    message: string | null;
    author_name: string | null;
    committed_at: string | null;
  }[];
  top_files: {
    id: string;
    path: string;
    language: string | null;
    size_bytes: number | null;
    symbol_count: number;
  }[];
};

export type Paged<T> = {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
};

export type FileSummary = {
  id: string;
  path: string;
  language: string | null;
  size_bytes: number | null;
  symbol_count: number;
};

export type EvidenceHit = {
  chunk_id: string | null;
  file_path: string;
  symbol_name: string | null;
  start_line: number | null;
  end_line: number | null;
  score: number;
  snippet: string;
};

export type Investigation = {
  id: string;
  organization_id: string;
  repository_id: string | null;
  title: string;
  status: string;
  summary: string | null;
  created_at: string;
  updated_at: string;
};

export type InvestigationAnalysis = {
  investigation: Investigation;
  evidence: EvidenceHit[];
};

export type BugReport = {
  id: string;
  organization_id: string;
  repository_id: string | null;
  investigation_id: string | null;
  title: string;
  description: string | null;
  severity: string;
  status: string;
  created_at: string;
  updated_at: string;
};

export type CodePatch = {
  id: string;
  repository_id: string;
  repository_name: string | null;
  bug_report_id: string | null;
  investigation_id: string | null;
  diff: string;
  status: string;
  created_at: string;
  updated_at: string;
};

export type AgentTask = {
  id: string;
  title: string;
  status: string;
  created_at: string;
  updated_at: string;
};

export type AgentMessage = {
  id: string;
  role: string;
  content: string;
  created_at: string;
};

export type AgentRun = {
  id: string;
  organization_id: string;
  repository_id: string | null;
  agent_name: string;
  status: string;
  input_summary: string | null;
  output_summary: string | null;
  started_at: string | null;
  finished_at: string | null;
  created_at: string;
};

export type AgentRunDetail = AgentRun & {
  tasks: AgentTask[];
  messages: AgentMessage[];
};

export type SecurityFinding = {
  id: string;
  organization_id: string;
  repository_id: string;
  repository_name: string | null;
  file_id: string | null;
  file_path: string | null;
  title: string;
  severity: string;
  status: string;
  description: string | null;
  recommendation: string | null;
  detected_at: string;
  resolved_at: string | null;
};

export type SecurityScanResult = {
  repository_id: string;
  scanned_chunks: number;
  findings_created: number;
  by_severity: Record<string, number>;
};

export type TestResult = {
  id: string;
  name: string;
  status: string;
  duration_ms: number | null;
  error_message: string | null;
};

export type TestRunCounts = {
  total: number;
  passed: number;
  failed: number;
  not_executed: number;
};

export type TestRun = {
  id: string;
  organization_id: string;
  repository_id: string;
  repository_name: string | null;
  commit_sha: string | null;
  status: string;
  started_at: string | null;
  finished_at: string | null;
  created_at: string;
  counts: TestRunCounts;
};

export type TestRunDetail = TestRun & { results: TestResult[] };

export type UsageSummary = {
  resource_type: string;
  unit: string;
  total: number;
};

export type Analytics = {
  organization_id: string;
  workspaces: number;
  members: number;
  repositories: number;
  files: number;
  symbols: number;
  dependencies: number;
  chunks: number;
  ingestion_jobs: Record<string, number>;
  investigations: number;
  bug_reports: number;
  code_patches: number;
  agent_runs: number;
  security_findings: Record<string, number>;
  test_runs: Record<string, number>;
  usage: UsageSummary[];
};

export const api = {
  health: () => apiFetch<{ status: string }>("/api/v1/health/live"),
  me: () =>
    apiFetch<{
      user: {
        id: string;
        email: string;
        full_name: string | null;
        is_verified: boolean;
        is_active: boolean;
        created_at: string;
      };
      organizations: Organization[];
    }>("/api/v1/auth/me"),
  organizations: () => apiFetch<Organization[]>("/api/v1/organizations"),
  workspaces: (orgId: string) => apiFetch<Workspace[]>(`/api/v1/organizations/${orgId}/workspaces`),
  repositories: (orgId: string, workspaceId: string) =>
    apiFetch<Repository[]>(`/api/v1/organizations/${orgId}/workspaces/${workspaceId}/repositories`),
  createRepository: (
    orgId: string,
    workspaceId: string,
    payload: { name: string; default_branch: string },
  ) =>
    apiFetch<Repository>(`/api/v1/organizations/${orgId}/workspaces/${workspaceId}/repositories`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  uploadRepositoryZip: (
    orgId: string,
    workspaceId: string,
    payload: { name: string; branch: string; archive: File },
  ) =>
    apiFetch<{
      repository_id: string;
      job_id: string;
      status: string;
      file_count: number;
      error_message: string | null;
    }>(
      `/api/v1/organizations/${orgId}/workspaces/${workspaceId}/repositories/upload?name=${encodeURIComponent(payload.name)}&branch=${encodeURIComponent(payload.branch)}`,
      {
        method: "POST",
        headers: { "Content-Type": "application/zip" },
        body: payload.archive,
      },
    ),
  startIngestion: (
    repoId: string,
    payload: { clone_url: string; branch: string; background?: boolean },
  ) =>
    apiFetch<IngestionJob>(`/api/v1/repositories/${repoId}/ingestions`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  ingestionJob: (jobId: string) => apiFetch<IngestionJob>(`/api/v1/ingestions/${jobId}`),
  ingestionJobs: (repoId: string) =>
    apiFetch<IngestionJob[]>(`/api/v1/repositories/${repoId}/ingestions`),
  repoOverview: (repoId: string) =>
    apiFetch<RepositoryOverview>(`/api/v1/repositories/${repoId}/overview`),
  repoFiles: (
    repoId: string,
    params: { query?: string; language?: string; page?: number; page_size?: number },
  ) => apiFetch<Paged<FileSummary>>(`/api/v1/repositories/${repoId}/files${queryString(params)}`),
  fileContent: (repoId: string, fileId: string) =>
    apiFetch<{
      id: string;
      path: string;
      language: string | null;
      content: string;
      truncated: boolean;
    }>(`/api/v1/repositories/${repoId}/files/${fileId}/content`),
  graph: (repoId: string, params?: { node_limit?: number; edge_limit?: number }) =>
    apiFetch<unknown>(`/api/v1/repositories/${repoId}/graph${queryString(params ?? {})}`),
  symbols: (
    repoId: string,
    params?: { query?: string; kind?: string; limit?: number; offset?: number },
  ) => apiFetch<unknown[]>(`/api/v1/repositories/${repoId}/symbols${queryString(params ?? {})}`),
  symbolsPage: (
    repoId: string,
    params: { query?: string; kind?: string; page?: number; page_size?: number },
  ) =>
    apiFetch<Paged<SymbolSummary>>(
      `/api/v1/repositories/${repoId}/symbols/paged${queryString(params)}`,
    ),

  investigations: (orgId: string, repoId?: string) =>
    apiFetch<Investigation[]>(
      `/api/v1/organizations/${orgId}/investigations${queryString({ repository_id: repoId })}`,
    ),
  createInvestigation: (
    orgId: string,
    payload: { repository_id?: string; title: string; summary?: string },
  ) =>
    apiFetch<Investigation>(`/api/v1/organizations/${orgId}/investigations`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  analyzeInvestigation: (investigationId: string) =>
    apiFetch<InvestigationAnalysis>(`/api/v1/investigations/${investigationId}/analyze`, {
      method: "POST",
    }),

  bugReports: (orgId: string, repoId?: string) =>
    apiFetch<BugReport[]>(
      `/api/v1/organizations/${orgId}/bug-reports${queryString({ repository_id: repoId })}`,
    ),
  createBugReport: (
    orgId: string,
    payload: {
      repository_id?: string;
      title: string;
      description?: string;
      severity: string;
    },
  ) =>
    apiFetch<BugReport>(`/api/v1/organizations/${orgId}/bug-reports`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateBugReport: (bugReportId: string, payload: { status?: string; severity?: string }) =>
    apiFetch<BugReport>(`/api/v1/bug-reports/${bugReportId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  patches: (orgId: string, repoId?: string) =>
    apiFetch<CodePatch[]>(
      `/api/v1/organizations/${orgId}/patches${queryString({ repository_id: repoId })}`,
    ),
  approvePatch: (patchId: string) =>
    apiFetch<CodePatch>(`/api/v1/patches/${patchId}/approve`, { method: "POST" }),
  rejectPatch: (patchId: string) =>
    apiFetch<CodePatch>(`/api/v1/patches/${patchId}/reject`, { method: "POST" }),

  agentRuns: (orgId: string, repoId?: string) =>
    apiFetch<AgentRun[]>(
      `/api/v1/organizations/${orgId}/agent-runs${queryString({ repository_id: repoId })}`,
    ),
  createAgentRun: (
    orgId: string,
    payload: { agent_name: string; repository_id?: string; query: string },
  ) =>
    apiFetch<AgentRunDetail>(`/api/v1/organizations/${orgId}/agent-runs`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  agentRun: (runId: string) => apiFetch<AgentRunDetail>(`/api/v1/agent-runs/${runId}`),

  securityFindings: (orgId: string, repoId?: string) =>
    apiFetch<SecurityFinding[]>(
      `/api/v1/organizations/${orgId}/security-findings${queryString({ repository_id: repoId })}`,
    ),
  runSecurityScan: (repoId: string) =>
    apiFetch<SecurityScanResult>(`/api/v1/repositories/${repoId}/security-scan`, {
      method: "POST",
    }),
  updateSecurityFinding: (findingId: string, status: string) =>
    apiFetch<SecurityFinding>(`/api/v1/security-findings/${findingId}`, {
      method: "PATCH",
      body: JSON.stringify({ status }),
    }),

  testRuns: (orgId: string, repoId?: string) =>
    apiFetch<TestRun[]>(
      `/api/v1/organizations/${orgId}/test-runs${queryString({ repository_id: repoId })}`,
    ),
  startTestRun: (repoId: string) =>
    apiFetch<TestRunDetail>(`/api/v1/repositories/${repoId}/test-runs`, { method: "POST" }),
  testRun: (testRunId: string) => apiFetch<TestRunDetail>(`/api/v1/test-runs/${testRunId}`),

  analytics: (orgId: string) => apiFetch<Analytics>(`/api/v1/organizations/${orgId}/analytics`),

  missions: (orgId: string, repoId?: string) =>
    apiFetch<any[]>(
      `/api/v1/organizations/${orgId}/missions${queryString({ repository_id: repoId })}`,
    ),
  createMission: (orgId: string, payload: { title: string; repository_id?: string }) =>
    apiFetch<any>(`/api/v1/organizations/${orgId}/missions`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  mission: (missionId: string) => apiFetch<any>(`/api/v1/missions/${missionId}`),
  pauseMission: (missionId: string) =>
    apiFetch<any>(`/api/v1/missions/${missionId}/pause`, { method: "POST" }),
  resumeMission: (missionId: string) =>
    apiFetch<any>(`/api/v1/missions/${missionId}/resume`, { method: "POST" }),
  cancelMission: (missionId: string) =>
    apiFetch<any>(`/api/v1/missions/${missionId}/cancel`, { method: "POST" }),
  retryMission: (missionId: string) =>
    apiFetch<any>(`/api/v1/missions/${missionId}/retry`, { method: "POST" }),
  completeMission: (missionId: string) =>
    apiFetch<any>(`/api/v1/missions/${missionId}/complete`, { method: "POST" }),
  failMission: (missionId: string) =>
    apiFetch<any>(`/api/v1/missions/${missionId}/fail`, { method: "POST" }),
  approvals: (orgId: string, status?: string, missionId?: string) =>
    apiFetch<any[]>(
      `/api/v1/organizations/${orgId}/approvals${queryString({ approval_status: status, mission_id: missionId })}`,
    ),
  createApproval: (orgId: string, payload: Record<string, unknown>) =>
    apiFetch<any>(`/api/v1/organizations/${orgId}/approvals`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  approveApproval: (approvalId: string, reason?: string) =>
    apiFetch<any>(`/api/v1/approvals/${approvalId}/approve`, {
      method: "POST",
      body: JSON.stringify({ reason }),
    }),
  denyApproval: (approvalId: string, reason?: string) =>
    apiFetch<any>(`/api/v1/approvals/${approvalId}/deny`, {
      method: "POST",
      body: JSON.stringify({ reason }),
    }),

  notifications: (orgId: string, severity?: string, isRead?: boolean) =>
    apiFetch<any[]>(
      `/api/v1/organizations/${orgId}/notifications${queryString({ severity, is_read: isRead })}`,
    ),
  createNotification: (orgId: string, payload: Record<string, unknown>) =>
    apiFetch<any>(`/api/v1/organizations/${orgId}/notifications`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  markNotificationRead: (id: string) =>
    apiFetch<any>(`/api/v1/notifications/${id}/read`, { method: "POST" }),
  markAllNotificationsRead: (orgId: string) =>
    apiFetch<any>(`/api/v1/organizations/${orgId}/notifications/read-all`, { method: "POST" }),

  downloadRepository: async (orgId: string, repoId: string) => {
    let token = accessToken;
    if (!token) token = await refreshSession();
    const url = apiUrl(
      `/api/v1/repositories/${repoId}/download?organization_id=${orgId}`,
    );
    const request = (access: string | null) =>
      fetch(url, {
        credentials: "include",
        headers: access ? { Authorization: `Bearer ${access}` } : {},
      });
    let response = await request(token);
    if (response.status === 401) {
      token = await refreshSession();
      if (token) response = await request(token);
    }
    if (!response.ok) {
      throw new ApiError(response.status, await readErrorMessage(response));
    }
    return response;
  },
  publishToGitHub: (orgId: string, repoId: string, payload: Record<string, unknown>) =>
    apiFetch<any>(`/api/v1/repositories/${repoId}/publish/github?organization_id=${orgId}`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
};
