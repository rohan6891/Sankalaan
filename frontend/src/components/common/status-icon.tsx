import { CircleCheck, CircleDashed, CircleHelp, CircleX, LoaderCircle } from "lucide-react";

import { cn } from "@/lib/utils";
import type { SessionStatus } from "@/types/api";

const ICONS = {
  idle: { icon: CircleDashed, label: "No run yet", className: "text-muted-foreground" },
  running: { icon: LoaderCircle, label: "Agent working", className: "animate-spin" },
  awaiting_input: { icon: CircleHelp, label: "Waiting for your answers", className: "" },
  completed: { icon: CircleCheck, label: "Done", className: "text-muted-foreground" },
  failed: { icon: CircleX, label: "Run failed", className: "" },
} satisfies Record<SessionStatus, { icon: typeof CircleCheck; label: string; className: string }>;

export function statusLabel(status: SessionStatus): string {
  return ICONS[status].label;
}

/** Monochrome status: the shape tells the state (spinner, question, check, cross). */
export function StatusIcon({ status, className }: { status: SessionStatus; className?: string }) {
  const { icon: Icon, label, className: tone } = ICONS[status];
  return <Icon aria-label={label} className={cn("size-3.5 shrink-0", tone, className)} />;
}
