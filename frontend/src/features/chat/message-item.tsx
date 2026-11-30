"use client";

import { CircleHelp, Info, TriangleAlert } from "lucide-react";

import { LogoMark } from "@/components/common/logo";
import { RichText } from "@/components/common/rich-text";
import { EditDiffs } from "@/features/chat/edit-diffs";
import { VersionChip } from "@/features/chat/version-chip";
import type { ChatMessage, DocumentVersion } from "@/types/api";

interface Props {
  message: ChatMessage;
  versions: DocumentVersion[];
}

export function MessageItem({ message, versions }: Props) {
  const { role, content, data } = message;

  if (role === "user") {
    return (
      <div className="flex justify-end">
        <div className="max-w-[85%] rounded-2xl bg-muted px-4 py-2.5 text-sm whitespace-pre-wrap">{content}</div>
      </div>
    );
  }

  if (role === "event") {
    return (
      <div className="flex gap-2.5 text-xs text-muted-foreground">
        <Info className="mt-0.5 size-3.5 shrink-0" />
        <div className="space-y-1.5">
          <p>{content}</p>
          {data.warnings?.map((warning) => (
            <p key={warning} className="flex items-center gap-1.5"><TriangleAlert className="size-3" /> {warning}</p>
          ))}
          {data.version_id && <VersionChip versionId={data.version_id} versions={versions} validation={data.validation} />}
        </div>
      </div>
    );
  }

  return (
    <div className="flex gap-3">
      <LogoMark className="mt-0.5 size-5" />
      <div className="min-w-0 flex-1 space-y-2.5">
        <RichText text={content} />
        {data.edits && data.edits.length > 0 && <EditDiffs edits={data.edits} />}
        {data.questions && data.questions.length > 0 && (
          <ul className="space-y-1 text-xs text-muted-foreground">
            {data.questions.map((question) => (
              <li key={question.id} className="flex gap-1.5"><CircleHelp className="mt-0.5 size-3 shrink-0" /> {question.prompt}</li>
            ))}
          </ul>
        )}
        {data.version_id && <VersionChip versionId={data.version_id} versions={versions} validation={data.validation} />}
      </div>
    </div>
  );
}
