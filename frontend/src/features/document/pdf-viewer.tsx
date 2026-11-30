"use client";

import { FileX } from "lucide-react";

import { EmptyState } from "@/components/common/empty-state";
import { versionsApi } from "@/lib/api";
import type { DocumentVersion } from "@/types/api";

export function PdfViewer({ sessionId, version }: { sessionId: string; version: DocumentVersion }) {
  if (!version.artifacts.pdf) {
    return (
      <EmptyState
        icon={<FileX />}
        title={version.kind === "original" ? "This is your original upload" : "No PDF for this version"}
        description={version.kind === "original"
          ? "Send a message to let the agent format it for your journal."
          : "Compilation failed — open the LaTeX tab to see and fix the error."}
      />
    );
  }
  return (
    <iframe
      key={version.id}
      title={`Version ${version.number} PDF`}
      src={`${versionsApi.fileUrl(sessionId, version.id, "pdf")}#view=FitH`}
      className="size-full bg-muted"
    />
  );
}
