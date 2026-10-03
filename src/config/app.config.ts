/**
 * app.config.ts — Single Source of Frontend Configuration
 * =========================================================
 * All configurable values of the frontend live in this one file.
 *
 * - Environment-specific values (backend URLs) come from `frontend/.env.local`
 *   via NEXT_PUBLIC_* variables, with local-development fallbacks.
 *   NOTE: the browser bundle can never hold secrets — anything NEXT_PUBLIC_
 *   is public. Secrets belong only in backend/.env.
 * - Application configuration (UI behaviour, editor, labels) is defined here.
 *
 * Next.js only inlines NEXT_PUBLIC_* when accessed statically
 * (`process.env.NEXT_PUBLIC_X`), so each variable is read explicitly below.
 */

const stripTrailingSlash = (url: string) => url.replace(/\/+$/, "");

// ── Environment-specific (from .env.local) ───────────────────────────────
const BACKEND_URL = stripTrailingSlash(
  process.env.NEXT_PUBLIC_BACKEND_URL ?? "http://localhost:8000",
);
const BACKEND_WS_URL = stripTrailingSlash(
  process.env.NEXT_PUBLIC_BACKEND_WS_URL ?? BACKEND_URL.replace(/^http/, "ws"),
);

// ── Application configuration ────────────────────────────────────────────
export const appConfig = {
  app: {
    name: "Sankalan",
    tagline: "Formatting Agent",
    description:
      "Journal-aware formatting of research papers — select a journal, chat with the agent, edit and compile LaTeX in the browser.",
  },

  api: {
    backendUrl: BACKEND_URL,
    /** Must match backend config.py → app.api_prefix */
    restBaseUrl: `${BACKEND_URL}/api`,
    /** Must match backend config.py → app.ws_prefix */
    wsBaseUrl: `${BACKEND_WS_URL}/ws`,
    paths: {
      sessions: "/sessions",
      journals: "/journals",
      artifactContent: "/artifact-content",
      agentSocket: "/agent",
    },
  },

  /** Must match backend config.py → storage.buckets */
  storage: {
    outputsBucket: "outputs",
  },

  ui: {
    editor: {
      language: "latex",
      theme: "vs-dark",
      fontSize: 13,
      wordWrap: "on" as const,
    },
  },
} as const;

export type AppConfig = typeof appConfig;
