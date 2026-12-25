"use client";

import { Page, PageHeader } from "@/components/layout/page";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";

const PROVIDERS = [
  {
    name: "OpenAI",
    status: "Configured via environment",
    hint: "Set REPOMIND_OPENAI_API_KEY and REPOMIND_OPENAI_MODEL.",
  },
  {
    name: "Anthropic",
    status: "Configured via environment",
    hint: "Set REPOMIND_ANTHROPIC_API_KEY and REPOMIND_ANTHROPIC_MODEL.",
  },
  {
    name: "Gemini",
    status: "Configured via environment",
    hint: "Set REPOMIND_GEMINI_API_KEY and REPOMIND_GEMINI_MODEL.",
  },
  {
    name: "Ollama (local)",
    status: "Configured via environment",
    hint: "Runs on localhost:11434. Set REPOMIND_OLLAMA_MODEL.",
  },
];

export function ModelsView() {
  return (
    <Page>
      <PageHeader
        eyebrow="Settings"
        title="Model routes"
        description="Model provider selection is controlled by backend environment variables."
      />
      <Card>
        <CardHeader>
          <CardTitle className="text-base">Model routes</CardTitle>
          <CardDescription>
            Secrets are never exposed in the browser. Configure providers in the backend
            environment.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-3">
          {PROVIDERS.map((provider) => (
            <div
              key={provider.name}
              className="flex flex-col gap-2 rounded-xl border border-border bg-muted/20 p-4 sm:flex-row sm:items-start sm:justify-between"
            >
              <div className="space-y-1">
                <p className="font-medium text-foreground">{provider.name}</p>
                <p className="text-xs text-muted-foreground">{provider.hint}</p>
              </div>
              <Badge variant="outline">{provider.status}</Badge>
            </div>
          ))}
        </CardContent>
      </Card>
    </Page>
  );
}
