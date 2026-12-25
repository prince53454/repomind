"use client";

import { Page, PageHeader } from "@/components/layout/page";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";

const SERVICES = [
  {
    name: "GitHub",
    category: "Source control",
    description:
      "Read repository snapshots over HTTPS for ingestion. Pushing and pull requests stay disabled.",
    status: "Configured via environment",
    hint: "Set clone URLs per repository. No write credentials are stored.",
  },
  {
    name: "GitLab",
    category: "Source control",
    description: "Read repository snapshots from GitLab projects on a connected host.",
    status: "Not configured",
    hint: "Add a host URL and a read-only token in the backend environment to enable.",
  },
  {
    name: "Local model runtime",
    category: "Models",
    description: "Serves open-weight models on the operator host without sending code off-site.",
    status: "Configured via environment",
    hint: "Ollama runs on localhost:11434. Point REPOMIND_LLM_* settings to enable.",
  },
  {
    name: "Slack",
    category: "Notifications",
    description: "Send run and verification summaries to a team channel.",
    status: "Not configured",
    hint: "Choose a workspace and channel in the backend environment to enable.",
  },
  {
    name: "Artifact storage",
    category: "Storage",
    description: "S3-compatible bucket for diffs, logs and test reports.",
    status: "Not configured",
    hint: "Set endpoint, bucket and region in the backend environment to enable.",
  },
];

export function IntegrationsView() {
  return (
    <Page>
      <PageHeader
        eyebrow="Settings"
        title="Connected services"
        description="Integration state is controlled by backend environment variables, not by this page."
      />
      <Card>
        <CardHeader>
          <CardTitle className="text-base">Connected services</CardTitle>
          <CardDescription>
            This page reports configuration status. Secrets and credentials are never exposed here.
          </CardDescription>
        </CardHeader>
        <CardContent className="grid gap-4 md:grid-cols-2">
          {SERVICES.map((service) => (
            <div
              key={service.name}
              className="space-y-3 rounded-xl border border-border bg-muted/20 p-4"
            >
              <div className="flex items-start justify-between gap-3">
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <p className="font-medium text-foreground">{service.name}</p>
                    <Badge variant="outline" className="text-[10px]">
                      {service.category}
                    </Badge>
                  </div>
                  <p className="text-sm text-muted-foreground">{service.description}</p>
                </div>
                <Badge variant={service.status.startsWith("Configured") ? "default" : "outline"}>
                  {service.status}
                </Badge>
              </div>
              <p className="text-xs text-muted-foreground">{service.hint}</p>
            </div>
          ))}
        </CardContent>
      </Card>
    </Page>
  );
}
