export interface PreviewModel {
  id: string;
  name: string;
  provider: string;
  role: string;
  context: string;
  status: "Local" | "Hosted · off";
  note: string;
}

export const PREVIEW_MODELS: PreviewModel[] = [
  {
    id: "qwen-coder-32b",
    name: "Qwen2.5 Coder 32B",
    provider: "Local runtime",
    role: "Coding and repair",
    context: "32K tokens",
    status: "Local",
    note: "Default model for evidence gathering and patch authoring.",
  },
  {
    id: "llama-70b",
    name: "Llama 3.3 70B",
    provider: "Local runtime",
    role: "Reasoning and review",
    context: "128K tokens",
    status: "Local",
    note: "Used for run summaries and hypothesis ranking.",
  },
  {
    id: "qwen-coder-7b",
    name: "Qwen2.5 Coder 7B",
    provider: "Local runtime",
    role: "Fast triage",
    context: "32K tokens",
    status: "Local",
    note: "Small, fast model for report classification.",
  },
  {
    id: "nomic-embed",
    name: "nomic-embed-text",
    provider: "Local runtime",
    role: "Embeddings",
    context: "8K tokens",
    status: "Local",
    note: "Builds the vector half of hybrid retrieval.",
  },
  {
    id: "hosted-small",
    name: "Hosted small model",
    provider: "Optional provider",
    role: "Escape hatch",
    context: "128K tokens",
    status: "Hosted · off",
    note: "Hosted models stay off until an operator enables them.",
  },
];

export interface PreviewIntegration {
  id: string;
  name: string;
  category: string;
  description: string;
  connected: boolean;
  statusLabel: string;
  configHint: string;
}

export const PREVIEW_INTEGRATIONS: PreviewIntegration[] = [
  {
    id: "github",
    name: "GitHub",
    category: "Source control",
    description: "Read repository snapshots over HTTPS. Pushing and pull requests stay disabled.",
    connected: true,
    statusLabel: "Configured in preview",
    configHint: "Read-only access · no write credentials",
  },
  {
    id: "gitlab",
    name: "GitLab",
    category: "Source control",
    description: "Read repository snapshots from GitLab projects on a connected host.",
    connected: false,
    statusLabel: "Not configured",
    configHint: "Add a host URL and a read-only token",
  },
  {
    id: "ollama",
    name: "Local model runtime",
    category: "Models",
    description: "Serves open-weight models on the operator host without sending code off-site.",
    connected: true,
    statusLabel: "Local runtime",
    configHint: "localhost:11434 · local only",
  },
  {
    id: "slack",
    name: "Slack",
    category: "Notifications",
    description: "Send run and verification summaries to a team channel.",
    connected: false,
    statusLabel: "Not configured",
    configHint: "Choose a workspace and channel",
  },
  {
    id: "artifact-store",
    name: "Artifact storage",
    category: "Storage",
    description: "S3-compatible bucket for diffs, logs and test reports.",
    connected: false,
    statusLabel: "Not configured",
    configHint: "Endpoint, bucket and region",
  },
];
