/** use-catalog.ts — Static-ish data: system capabilities and the journal catalog. */

import { useCallback } from "react";
import useSWR from "swr";

import { journalsApi, systemApi } from "@/lib/api";
import { keys } from "@/hooks/keys";
import type { ArticleTypeSummary, JournalChoice, JournalSummary } from "@/types/api";

export function useSystem() {
  return useSWR(keys.system, systemApi.info, { revalidateOnFocus: false });
}

export function useJournals() {
  const { data: journals = [], error, isLoading } = useSWR(keys.journals, journalsApi.list, {
    revalidateOnFocus: false,
  });
  const { data: system } = useSystem();

  const describe = useCallback(
    (choice: JournalChoice | null): { journal?: JournalSummary; articleType?: ArticleTypeSummary } => {
      const journal = journals.find((j) => j.id === choice?.journalId);
      return { journal, articleType: journal?.article_types.find((t) => t.id === choice?.articleType) };
    },
    [journals],
  );

  /** False when the compiler is known NOT to have this document class installed. */
  const isBuildable = useCallback(
    (documentClass: string) => system?.compiler.classes[documentClass] !== false,
    [system],
  );

  return { journals, error, isLoading, describe, isBuildable };
}
