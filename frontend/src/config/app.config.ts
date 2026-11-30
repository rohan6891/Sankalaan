/**
 * app.config.ts — Single Source of Frontend Configuration
 * =========================================================
 * - Environment-specific values (backend URL) come from `frontend/.env.local`
 *   via NEXT_PUBLIC_* variables, with local-development fallbacks.
 *   The browser bundle can never hold secrets — anything NEXT_PUBLIC_ is public.
 * - Everything else (API paths, UI behaviour, editor, timings) is defined here.
 *
 * Next.js only inlines NEXT_PUBLIC_* when accessed statically
 * (`process.env.NEXT_PUBLIC_X`), so each variable is read explicitly below.
 */

const stripTrailingSlash = (url: string) => url.replace(/\/+$/, "");

// ── Environment-specific (from .env.local) ───────────────────────────────
// `||`, not `??`: an empty variable (e.g. an unset Docker build arg) means "use the default"
// 127.0.0.1, not "localhost": browsers try HTTPS first when navigating to a host name (the PDF
// iframe, download links), which a plain-HTTP backend answers with "invalid response"
const BACKEND_URL = stripTrailingSlash(process.env.NEXT_PUBLIC_BACKEND_URL || "http://127.0.0.1:8000");
const BACKEND_WS_URL = stripTrailingSlash(
  process.env.NEXT_PUBLIC_BACKEND_WS_URL || BACKEND_URL.replace(/^http/, "ws"),
);

export const appConfig = {
  app: {
    name: "Sankalan",
    description: "Journal-aware formatting of research papers — pick a journal, chat with the agent, edit and compile LaTeX in the browser.",
  },

  api: {
    /** Must match backend config.py → app.api_prefix */
    restBaseUrl: `${BACKEND_URL}/api`,
    /** Must match backend config.py → app.ws_prefix */
    wsBaseUrl: `${BACKEND_WS_URL}/ws`,
    agentSocketPath: "/agent",
  },

  ui: {
    /** Where the chat list sits ("left" like Claude Code, or "right"). */
    sidebarPosition: "left" as "left" | "right",
    sidebarWidthPx: 272,
    /** Below this window width the sidebar starts collapsed to its icon rail. */
    sidebarAutoCollapseBelowPx: 1024,
    /** Below this window width chat and document stack: the document opens over the chat. */
    stackedLayoutBelowPx: 768,
    /** Document pane (TeX / PDF / checks) — percentage of the main area. */
    documentPane: { defaultOpen: true, defaultSizePct: 50, minSizePct: 30 },
    chat: { minSizePct: 30 },
    /** Upload formats shown before /system has answered. */
    fallbackUploadFormats: [".pdf", ".docx", ".tex", ".md", ".txt"],
    composerMaxRows: 8,
  },

  editor: {
    language: "latex",
    fontSize: 13,
    wordWrap: "on" as const,
    themes: { light: "vs", dark: "vs-dark" },
    /** Monaco is served by this app (scripts/copy-monaco.mjs), never from a CDN. */
    monacoBasePath: "/monaco/vs",
  },

  timing: {
    /** Reconnect delay after the agent socket drops (ms). */
    socketReconnectMs: 2000,
    /** How often the session list refreshes in the background (ms). */
    sessionsRefreshMs: 15000,
  },
} as const;

export type AppConfig = typeof appConfig;
