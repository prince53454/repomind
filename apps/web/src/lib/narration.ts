"use client";

import { useMemo } from "react";

import { useEventStream } from "./use-events";
import type { RepoEvent } from "./use-events";

export type Verbosity = "minimal" | "normal" | "detailed";

export type NarrationType =
  "status" | "action" | "finding" | "decision" | "warning" | "error" | "approval" | "completion";

export type NarrationMessage = {
  id: string;
  missionId: string;
  eventId: string | null;
  timestamp: string;
  type: NarrationType;
  text: string;
  evidence?: string[];
  next?: string;
  uncertainty?: string;
  actionRequired?: boolean;
};

const VERBOSITY_RANK: Record<Verbosity, number> = {
  minimal: 0,
  normal: 1,
  detailed: 2,
};

type Level = 0 | 1 | 2;

function payloadString(event: RepoEvent, key: string): string | null {
  const value = event.payload?.[key];
  return typeof value === "string" ? value : null;
}

function payloadNumber(event: RepoEvent, key: string): number | null {
  const value = event.payload?.[key];
  return typeof value === "number" ? value : null;
}

export function narrateEvents(events: RepoEvent[], verbosity: Verbosity): NarrationMessage[] {
  const out: NarrationMessage[] = [];
  const seen = new Set<string>();
  let lastText = "";
  const counters = { files: 0, symbols: 0, dependencies: 0, findings: 0 };

  const push = (msg: NarrationMessage, level: Level) => {
    if (VERBOSITY_RANK[verbosity] < level) return;
    if (msg.text === lastText) return;
    out.push(msg);
    lastText = msg.text;
  };

  const make = (
    type: NarrationType,
    text: string,
    extra: Partial<NarrationMessage> = {},
  ): NarrationMessage => ({
    id: "",
    missionId: "",
    eventId: null,
    timestamp: "",
    type,
    text,
    ...extra,
  });

  for (const event of events) {
    if (seen.has(event.event_id)) continue;
    seen.add(event.event_id);

    const missionId = event.mission_id;
    const ts = event.timestamp;
    const build = (m: NarrationMessage): NarrationMessage => ({
      ...m,
      id: `${event.event_id}:${m.type}`,
      missionId,
      eventId: event.event_id,
      timestamp: ts,
    });

    switch (event.event_type) {
      case "mission.created":
        push(
          build(
            make(
              "status",
              "A new mission has been created. I will start work when it is triggered.",
            ),
          ),
          0,
        );
        break;
      case "mission.started":
        push(
          build(
            make("status", "I have started the mission. I am preparing the tools and context.", {
              next: "I will report each step as it happens.",
            }),
          ),
          0,
        );
        break;
      case "mission.progress": {
        const summary = event.summary || payloadString(event, "message");
        push(
          build(make("status", summary ? `Progress: ${summary}` : "The mission is in progress.")),
          1,
        );
        break;
      }
      case "mission.paused":
        push(
          build(
            make(
              "status",
              "The mission is paused. I will wait for your instruction or a resume signal.",
            ),
          ),
          0,
        );
        break;
      case "mission.resumed":
        push(
          build(
            make("status", "The mission has resumed. I am continuing from the last checkpoint."),
          ),
          0,
        );
        break;
      case "mission.completed":
        push(
          build(
            make(
              "completion",
              `The mission is complete. ${event.summary || "All requested steps finished."} No further action is needed unless you want more detail.`,
            ),
          ),
          0,
        );
        break;
      case "mission.failed": {
        const err = payloadString(event, "error") || event.summary || "an unknown error";
        push(
          build(
            make("error", `The mission failed: ${err}. I could not complete the requested work.`, {
              uncertainty: "The cause may need further investigation.",
            }),
          ),
          0,
        );
        break;
      }
      case "agent.activated": {
        const agent = event.agent_id || payloadString(event, "agent") || "agent";
        push(
          build(
            make(
              "action",
              `I activated the ${agent}. I am now using it to analyze the repository.`,
              { next: "I will report its findings when it finishes." },
            ),
          ),
          1,
        );
        break;
      }
      case "agent.completed": {
        const agent = event.agent_id || "agent";
        const matches = payloadNumber(event, "matches");
        const text =
          matches !== null
            ? `The ${agent} finished. It cited ${matches} code matches.`
            : `The ${agent} finished. ${event.summary}`;
        push(build(make("completion", text)), 1);
        break;
      }
      case "agent.failed": {
        const agent = event.agent_id || "agent";
        const err = payloadString(event, "error") || event.summary || "an unknown error";
        push(build(make("error", `The ${agent} failed: ${err}.`)), 0);
        break;
      }
      case "planner.plan_created": {
        const n = payloadNumber(event, "steps") ?? payloadNumber(event, "step_count");
        const text =
          n !== null
            ? `I created a plan with ${n} steps. I will follow it to complete the task.`
            : `I created a plan. ${event.summary}`;
        push(build(make("decision", text)), 1);
        break;
      }
      case "repository.scan_started":
        push(
          build(
            make(
              "action",
              "I connected to the selected repository. I am examining its directory structure.",
              { next: "I will report file counts as I find them." },
            ),
          ),
          1,
        );
        break;
      case "repository.scan_progress": {
        const count = payloadNumber(event, "processed") ?? payloadNumber(event, "file_count");
        const text =
          count !== null
            ? `I have processed ${count} files so far. I am continuing the scan.`
            : `The scan is in progress. ${event.summary}`;
        push(build(make("status", text)), 2);
        break;
      }
      case "repository.scan_completed": {
        const count = payloadNumber(event, "file_count") ?? payloadNumber(event, "files");
        const text =
          count !== null
            ? `I found ${count} source files. I am now identifying the main application entry points.`
            : `The scan finished. ${event.summary}`;
        push(build(make("completion", text)), 1);
        break;
      }
      case "file.discovered": {
        counters.files += 1;
        if (counters.files % 25 === 0) {
          push(
            build(
              make(
                "status",
                `I have discovered ${counters.files} files so far. I am continuing the scan.`,
              ),
            ),
            2,
          );
        }
        break;
      }
      case "file.analyzed": {
        const path = payloadString(event, "path") || payloadString(event, "file_path");
        if (path) {
          push(
            build(make("action", `I analyzed ${path}. I extracted its symbols and dependencies.`)),
            2,
          );
        }
        break;
      }
      case "symbol.extracted": {
        counters.symbols += 1;
        if (counters.symbols % 50 === 0) {
          push(build(make("status", `I have extracted ${counters.symbols} symbols so far.`)), 2);
        }
        break;
      }
      case "dependency.discovered": {
        counters.dependencies += 1;
        const source = payloadString(event, "source") || payloadString(event, "from");
        const target = payloadString(event, "target") || payloadString(event, "to");
        if (source && target) {
          if (counters.dependencies <= 20 || verbosity === "detailed") {
            push(
              build(
                make(
                  "action",
                  `The ${source} module calls the ${target}. I am tracing that dependency to understand the request flow.`,
                ),
              ),
              1,
            );
          }
        } else if (counters.dependencies % 10 === 0) {
          push(
            build(
              make("status", `I have discovered ${counters.dependencies} dependencies so far.`),
            ),
            2,
          );
        }
        break;
      }
      case "search.started": {
        const query = payloadString(event, "query") || event.summary;
        push(
          build(
            make(
              "action",
              query
                ? `I started a search for "${query}". I am looking through the indexed code.`
                : "I started a search. I am looking through the indexed code.",
            ),
          ),
          1,
        );
        break;
      }
      case "search.completed": {
        const n =
          payloadNumber(event, "results") ??
          payloadNumber(event, "count") ??
          payloadNumber(event, "matches");
        const text =
          n !== null
            ? `The search finished. I found ${n} matching code locations.`
            : `The search finished. ${event.summary}`;
        push(build(make("completion", text)), 1);
        break;
      }
      case "tool.started": {
        const tool =
          payloadString(event, "tool") || payloadString(event, "name") || event.summary || "a tool";
        push(build(make("action", `I am running ${tool}. This may take a moment.`)), 2);
        break;
      }
      case "tool.completed": {
        const tool = payloadString(event, "tool") || payloadString(event, "name");
        const result = payloadString(event, "result") || event.summary;
        const text = tool
          ? `The ${tool} tool finished. ${result || ""}`.trim()
          : `The tool finished. ${result || ""}`.trim();
        push(build(make("completion", text || "The tool finished.")), 2);
        break;
      }
      case "tool.failed": {
        const tool = payloadString(event, "tool") || payloadString(event, "name") || "tool";
        const err = payloadString(event, "error") || event.summary || "an unknown error";
        push(
          build(
            make(
              "error",
              `The ${tool} failed: ${err}. I will try an alternative or report the issue.`,
            ),
          ),
          0,
        );
        break;
      }
      case "finding.discovered": {
        counters.findings += 1;
        const title = event.summary || payloadString(event, "title") || "a potential issue";
        push(
          build(
            make(
              "finding",
              `I found a potential issue: ${title}. This is not confirmed yet. I am checking the call sites.`,
              { uncertainty: "This finding is not confirmed. It may be a false positive." },
            ),
          ),
          1,
        );
        break;
      }
      case "bug.suspected":
        push(
          build(
            make(
              "finding",
              `I suspect a bug: ${event.summary}. I have not confirmed it. I am gathering more evidence.`,
              { uncertainty: "This is a suspicion, not a confirmed defect." },
            ),
          ),
          1,
        );
        break;
      case "bug.confirmed":
        push(
          build(
            make(
              "finding",
              `I confirmed a bug: ${event.summary}. ${payloadString(event, "details") || ""}`.trim(),
              { uncertainty: "Please review the evidence before applying a fix." },
            ),
          ),
          1,
        );
        break;
      case "patch.generated":
        push(
          build(
            make(
              "decision",
              "The proposed patch is ready. I have not modified your repository because approval is required.",
              { actionRequired: true, next: "Review and approve the patch to apply it." },
            ),
          ),
          0,
        );
        break;
      case "patch.review_required":
        push(
          build(
            make("approval", "This patch needs your review before it can be applied.", {
              actionRequired: true,
            }),
          ),
          0,
        );
        break;
      case "test.started":
        push(
          build(
            make("action", "I started the tests. I am running the available checks.", {
              next: "I will report the results when they finish.",
            }),
          ),
          1,
        );
        break;
      case "test.completed": {
        const passed = payloadNumber(event, "passed");
        const failed = payloadNumber(event, "failed");
        const text =
          passed !== null && failed !== null
            ? `The tests finished: ${passed} passed, ${failed} failed. The patch has not yet been merged.`
            : `The tests passed. ${event.summary} The patch has not yet been merged.`;
        push(build(make("completion", text)), 0);
        break;
      }
      case "test.failed": {
        const failed = payloadNumber(event, "failed");
        const text =
          failed !== null
            ? `Some tests failed: ${failed} failed. I am investigating the cause.`
            : `Some tests failed. ${event.summary} I am investigating the cause.`;
        push(build(make("error", text)), 0);
        break;
      }
      case "security.warning": {
        const msg = payloadString(event, "message") || event.summary || "a security issue";
        push(build(make("warning", `Security warning: ${msg}. Please review.`)), 0);
        break;
      }
      case "approval.required": {
        const action = payloadString(event, "action") || event.summary || "this action";
        push(
          build(
            make(
              "approval",
              `I need your approval to proceed: ${action}. No changes will be made until you approve.`,
              { actionRequired: true },
            ),
          ),
          0,
        );
        break;
      }
      case "approval.granted":
        push(build(make("status", "Approval granted. I am applying the change.")), 0);
        break;
      case "approval.denied":
        push(
          build(
            make("status", "Approval denied. I have stopped the action. No changes were made."),
          ),
          0,
        );
        break;
      case "token.usage_updated": {
        const tokens = payloadNumber(event, "tokens") ?? payloadNumber(event, "total_tokens");
        if (tokens !== null) {
          push(build(make("status", `Token usage updated: ${tokens} tokens used so far.`)), 2);
        }
        break;
      }
      default:
        if (event.summary) {
          push(build(make("status", `Update: ${event.summary}`)), 2);
        }
        break;
    }
  }

  return out;
}

export function useNarration(missionId: string | null, verbosity: Verbosity) {
  const { events } = useEventStream(missionId);
  return useMemo(() => narrateEvents(events, verbosity), [events, verbosity]);
}
