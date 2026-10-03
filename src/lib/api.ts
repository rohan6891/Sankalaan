import { appConfig } from "@/config/app.config";
import { JournalSummary, SessionState } from "@/types/formatting";

const { restBaseUrl: API_BASE, paths } = appConfig.api;

export async function createSession(
  journalId?: string,
  articleType?: string,
  title?: string,
): Promise<SessionState> {
  const res = await fetch(`${API_BASE}${paths.sessions}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ journal_id: journalId, article_type: articleType, title }),
  });
  if (!res.ok) throw new Error("Failed to create session");
  return res.json();
}

export async function getSession(sessionId: string): Promise<SessionState> {
  const res = await fetch(`${API_BASE}${paths.sessions}/${sessionId}`);
  if (!res.ok) throw new Error("Failed to fetch session");
  return res.json();
}

export async function listJournals(): Promise<JournalSummary[]> {
  const res = await fetch(`${API_BASE}${paths.journals}`);
  if (!res.ok) throw new Error("Failed to fetch journals");
  return res.json();
}

export async function getArtifactUrl(bucket: string, key: string): Promise<string> {
  const res = await fetch(`${API_BASE}${paths.artifactContent}/${bucket}/${encodeURIComponent(key)}`);
  if (!res.ok) throw new Error("Failed to fetch artifact");
  return res.url;
}
