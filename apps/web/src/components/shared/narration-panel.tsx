"use client";

import { useState } from "react";

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { useNarration } from "@/lib/narration";
import type { Verbosity } from "@/lib/narration";

const TYPE_STYLES: Record<string, string> = {
  status: "text-muted-foreground",
  action: "text-foreground",
  finding: "text-warning",
  decision: "text-primary",
  warning: "text-warning",
  error: "text-destructive",
  approval: "text-primary",
  completion: "text-success",
};

export function NarrationPanel({
  missionId,
  title = "AI narration",
}: {
  missionId: string | null;
  title?: string;
}) {
  const [verbosity, setVerbosity] = useState<Verbosity>("normal");
  const messages = useNarration(missionId, verbosity);

  return (
    <Card className="border-primary/20 bg-card/80">
      <CardHeader className="pb-2">
        <div className="flex items-center justify-between gap-2">
          <CardTitle className="flex items-center gap-2 text-sm font-medium">
            <span className="size-2 animate-pulse rounded-full bg-primary" />
            {title}
          </CardTitle>
          <div className="flex gap-1">
            {(["minimal", "normal", "detailed"] as Verbosity[]).map((level) => (
              <Button
                key={level}
                size="sm"
                variant={verbosity === level ? "default" : "outline"}
                onClick={() => setVerbosity(level)}
                className="h-7 px-2 text-xs capitalize"
              >
                {level}
              </Button>
            ))}
          </div>
        </div>
      </CardHeader>
      <CardContent>
        {messages.length === 0 ? (
          <p className="text-xs text-muted-foreground">
            No narration yet. Events will appear here as they happen.
          </p>
        ) : (
          <ol className="space-y-2">
            {messages.map((msg) => (
              <li key={msg.id} className="text-sm">
                <p className={`font-medium ${TYPE_STYLES[msg.type] ?? "text-foreground"}`}>
                  {msg.text}
                </p>
                {msg.uncertainty && (
                  <p className="text-xs text-muted-foreground">Note: {msg.uncertainty}</p>
                )}
                {msg.actionRequired && (
                  <p className="text-xs font-medium text-primary">Action required from you.</p>
                )}
                {msg.next && <p className="text-xs text-muted-foreground">Next: {msg.next}</p>}
              </li>
            ))}
          </ol>
        )}
      </CardContent>
    </Card>
  );
}
