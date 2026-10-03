"use client";

import { ArrowUpRight, CircleAlert, CircleCheck } from "lucide-react";

import { useWorkspace } from "@/features/workspace";
import { plural } from "@/lib/format";
import type { ChatMessage, DocumentVersion } from "@/types/api";

interface Props {
  versionId: string;
  versions: DocumentVersion[];
  validation?: ChatMessage["data"]["validation"];
}

/** Opens a version in the document pane. */
export function VersionChip({ versionId, versions, validation }: Props) {
  const { selectVersion, setPaneOpen, setPaneTab } = useWorkspace();
  const version = versions.find((v) => v.id === versionId);
  if (!version) return null;
  return (
    <button
      type="button"
      onClick={() => {
        selectVersion(version.id);
        setPaneOpen(true);
        setPaneTab(version.artifacts.pdf ? "pdf" : "latex");
      }}
      className="inline-flex items-center gap-2 rounded-lg border px-2.5 py-1.5 text-xs transition-colors hover:bg-accent"
    >
      <span className="font-mono">V{version.number}</span>
      {validation && (
        <span className="flex items-center gap-1 text-muted-foreground">
          {validation.passed ? <CircleCheck className="size-3.5" /> : <CircleAlert className="size-3.5" />}
          {validation.passed ? "all required checks pass" : `${plural(validation.errors, "issue")}`}
        </span>
      )}
      <ArrowUpRight className="size-3.5 opacity-60" />
    </button>
  );
}
