/** use-version-content.ts — LaTeX source and validation report of one version. */

import useSWR from "swr";

import { versionsApi } from "@/lib/api";
import { keys } from "@/hooks/keys";
import type { DocumentVersion } from "@/types/api";

const IMMUTABLE = { revalidateOnFocus: false, revalidateIfStale: false } as const; // versions never change

export function useVersionTex(sessionId: string, version?: DocumentVersion) {
  const key = version?.artifacts.tex ? keys.tex(sessionId, version.id) : null;
  return useSWR(key, () => versionsApi.text(sessionId, version!.id, "tex"), IMMUTABLE);
}

export function useVersionReport(sessionId: string, version?: DocumentVersion) {
  const key = version?.artifacts.report ? keys.report(sessionId, version.id) : null;
  return useSWR(key, () => versionsApi.report(sessionId, version!.id), IMMUTABLE);
}
