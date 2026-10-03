"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";
import { mutate } from "swr";

import { LogoMark } from "@/components/common/logo";
import { keys } from "@/hooks/keys";
import { useSystem } from "@/hooks/use-catalog";
import { sessionsApi } from "@/lib/api";
import { JournalPicker } from "@/features/journals";
import { useWorkspace } from "@/features/workspace";
import { Composer } from "@/features/chat/composer";
import type { Submission } from "@/features/chat/types";
import { uploadAttachment } from "@/features/chat/upload";
import type { JournalChoice } from "@/types/api";

const STEPS = [
  ["Attach", "a PDF, Word, LaTeX, Markdown or text file"],
  ["Choose", "the journal and article type"],
  ["Answer", "the agent's questions — then edit and compile"],
] as const;

/** Start screen: pick a journal, attach the paper, send → a new session that starts formatting. */
export function NewPaperView() {
  const router = useRouter();
  const { data: system } = useSystem();
  const { setPendingRun } = useWorkspace();
  const [picked, setPicked] = useState<JournalChoice | null>(null);
  const [busy, setBusy] = useState(false);

  const fallback = system && { journalId: system.default_journal.journal_id, articleType: system.default_journal.article_type };
  const journal = picked ?? fallback ?? null; // the backend's configured default journal

  async function start({ instructions, attachment }: Submission) {
    if (!attachment || !journal) return;
    setBusy(true);
    try {
      const session = await sessionsApi.create({ journal_id: journal.journalId, article_type: journal.articleType });
      await uploadAttachment(session.id, attachment);
      setPendingRun({ sessionId: session.id, instructions });
      await mutate(keys.sessions);
      router.push(`/s/${session.id}`);
    } catch (error) {
      toast.error((error as Error).message);
      setBusy(false);
    }
  }

  return (
    <div className="flex h-full flex-col items-center justify-center px-4">
      <div className="w-full max-w-2xl space-y-8">
        <div className="space-y-3 text-center">
          <LogoMark className="mx-auto size-10" />
          <h1 className="font-serif text-4xl tracking-tight">Format your paper for any journal.</h1>
          <p className="text-sm text-muted-foreground">
            Your words stay yours — the agent applies the journal&apos;s rules and asks when something is missing.
          </p>
        </div>
        <Composer
          onSubmit={start}
          requirePaper
          busy={busy}
          placeholder="Attach your paper, add any instructions, press Enter"
          toolbar={<JournalPicker value={journal} onChange={setPicked} />}
        />
        <ol className="grid grid-cols-1 gap-3 sm:grid-cols-3">
          {STEPS.map(([title, text], i) => (
            <li key={title} className="rounded-xl border p-3">
              <p className="font-mono text-[11px] text-muted-foreground">0{i + 1}</p>
              <p className="text-sm font-medium">{title}</p>
              <p className="text-xs text-muted-foreground">{text}</p>
            </li>
          ))}
        </ol>
      </div>
    </div>
  );
}
