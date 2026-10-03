"use client";

/**
 * workspace-context.tsx — UI state shared across the workspace panes
 * (which version is open, which tab, whether the pane is open, and a run
 * to start right after a new session's paper has been uploaded).
 * Server data lives in SWR hooks, not here.
 */

import { createContext, useContext, useMemo, useState, type ReactNode } from "react";

import { appConfig } from "@/config/app.config";

export type PaneTab = "pdf" | "latex" | "checks";

export interface PendingRun {
  sessionId: string;
  instructions: string;
}

interface WorkspaceState {
  selectedVersionId: string | null; // null = follow the latest version
  selectVersion: (id: string | null) => void;
  paneOpen: boolean;
  setPaneOpen: (open: boolean) => void;
  paneTab: PaneTab;
  setPaneTab: (tab: PaneTab) => void;
  pendingRun: PendingRun | null;
  setPendingRun: (run: PendingRun | null) => void;
}

const WorkspaceContext = createContext<WorkspaceState | null>(null);

export function WorkspaceProvider({ children }: { children: ReactNode }) {
  const [selectedVersionId, selectVersion] = useState<string | null>(null);
  const [paneOpen, setPaneOpen] = useState<boolean>(appConfig.ui.documentPane.defaultOpen);
  const [paneTab, setPaneTab] = useState<PaneTab>("pdf");
  const [pendingRun, setPendingRun] = useState<PendingRun | null>(null);

  const value = useMemo(
    () => ({ selectedVersionId, selectVersion, paneOpen, setPaneOpen, paneTab, setPaneTab, pendingRun, setPendingRun }),
    [selectedVersionId, paneOpen, paneTab, pendingRun],
  );
  return <WorkspaceContext.Provider value={value}>{children}</WorkspaceContext.Provider>;
}

export function useWorkspace(): WorkspaceState {
  const state = useContext(WorkspaceContext);
  if (!state) throw new Error("useWorkspace must be used inside <WorkspaceProvider>");
  return state;
}
