"use client";

import { Check, ChevronRight, LoaderCircle, TriangleAlert, X } from "lucide-react";

import { plural } from "@/lib/format";
import { cn } from "@/lib/utils";
import type { WorkspaceEvent } from "@/types/api";

const SHOWN = new Set(["status", "warning", "error"]);

/**
 * The trace of what the agent is doing (streamed over the WebSocket):
 * live while it works, then folded into a "Run log" line under the result.
 */
export function AgentActivity({ events, running }: { events: WorkspaceEvent[]; running: boolean }) {
  const steps = events.filter((event) => SHOWN.has(event.type));
  if (running) return <Steps steps={steps} running />;
  if (steps.length === 0) return null;
  return (
    <details className="group ml-8 font-mono text-xs text-muted-foreground">
      <summary className="flex cursor-pointer list-none items-center gap-1.5 hover:text-foreground [&::-webkit-details-marker]:hidden">
        <ChevronRight className="size-3 transition-transform group-open:rotate-90" />
        Run log · {plural(steps.length, "step")}
      </summary>
      <Steps steps={steps} running={false} className="mt-2 ml-1.5" />
    </details>
  );
}

function Steps({ steps, running, className }: { steps: WorkspaceEvent[]; running: boolean; className?: string }) {
  return (
    <div className={cn("ml-8 space-y-1.5 border-l pl-4 font-mono text-xs", className)}>
      {steps.map((event, i) => {
        const current = running && i === steps.length - 1 && event.type === "status";
        const Icon = event.type === "error" ? X : event.type === "warning" ? TriangleAlert : current ? LoaderCircle : Check;
        return (
          <p key={i} className={current ? "flex gap-2" : "flex gap-2 text-muted-foreground"}>
            <Icon className={`mt-0.5 size-3 shrink-0 ${current ? "animate-spin" : ""}`} />
            <span>{event.message}</span>
          </p>
        );
      })}
      {running && steps.length === 0 && (
        <p className="flex gap-2"><LoaderCircle className="mt-0.5 size-3 animate-spin" /> Starting the agent…</p>
      )}
    </div>
  );
}
