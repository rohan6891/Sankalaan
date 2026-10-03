# Sankalan — Formatting Agent UI

A Claude Code–style workspace for the Formatting Agent: papers on the side,
the conversation with the agent in the middle, and the document (PDF ·
LaTeX · Checks) in a collapsible pane. Strictly black and white.

```
[ papers ] [ chat with the agent ] [ V3 ▾  PDF · LaTeX · Checks   ⤓ ]
```

## What you can do

| | |
|---|---|
| Start | Attach a paper (upload `.pdf .docx .tex .md .txt`, or paste text), pick the journal, press Enter |
| Journal picker | Model-picker style: every journal × article type, searchable (`ieee conf`); classes the compiler lacks are tagged *not installed* |
| Live agent | Each step streams in; questions appear as a card (choices, a recommended answer, or skip) |
| Versions | Every run or edit is a new immutable version (V1 original → V2 formatted → V3 edited …); switch with the `V3 ▾` menu |
| Edit & compile | Edit the LaTeX in the browser, **Compile** → a new validated EDITED version |
| Checks | Each failed journal requirement with its fix; passed checks folded away |
| Download | PDF, Word (DOCX), LaTeX source, or the original upload |
| Sessions | Rename / delete (keyboard and touch accessible), light / dark theme |

Runs live on the server: reloading the page or losing the connection does
not stop the agent — the page picks the run up again.

## Run

```bash
cp .env.example .env.local      # point NEXT_PUBLIC_BACKEND_URL at the backend
npm install
npm run dev                     # http://localhost:3000
```

Also: `npm run build`, `npm run lint`, `npx tsc --noEmit`. The whole stack
(UI, API, compiler, PostgreSQL, MinIO) runs with `docker compose up -d --build`
from the repository root — see [../README.md](../README.md). The `Dockerfile`
builds a standalone Next.js server; `NEXT_PUBLIC_BACKEND_URL` is a build argument.

The LaTeX editor (Monaco) is served by the app itself: `scripts/copy-monaco.mjs`
copies it to `public/monaco` before `dev` and `build` — no CDN at runtime.

## Configuration

| Where | What |
|---|---|
| `.env.local` | `NEXT_PUBLIC_BACKEND_URL` (and optionally `NEXT_PUBLIC_BACKEND_WS_URL`). Public — never secrets. |
| `src/config/app.config.ts` | Everything else: API paths, sidebar side and width, pane sizes, responsive breakpoints, editor, timings. |

## Layout of the code

```
src/
  app/                    routes only — thin; compose features
    (workspace)/            shell: sidebar + chat + document pane
  config/app.config.ts    the one frontend config file
  types/api.ts            backend contracts (mirror the Pydantic models)
  lib/api/                REST client + one object per resource
  lib/ws/                 AgentSocket (WebSocket, queue, reconnect) — no React
  hooks/                  SWR data hooks, the live agent run, theme, media query
  components/ui/          shadcn primitives (base-ui)
  components/common/      small app-wide pieces (logo, icon button, empty state…)
  features/               one folder per feature, each with an index.ts
    sessions/  journals/  chat/  document/  workspace/
```

Rules that keep it modular:

- Components never call `fetch` — data comes from `hooks/`, which use `lib/api`.
- Features import each other only through their `index.ts`.
- Server data lives in SWR; only UI state (open version, tab, pane) is in
  `features/workspace` context.
- No hard-coded URLs, sizes or timings in components — they come from
  `app.config.ts`.

## Responsive behaviour

- Below `sidebarAutoCollapseBelowPx` (1024) the sidebar starts as an icon rail.
- Below `stackedLayoutBelowPx` (768) chat and document stack: the document
  opens as a full layer over the chat.
- The pane header adapts to the pane's own width (container queries), so a
  narrow pane shows icons instead of labels rather than overlapping.
