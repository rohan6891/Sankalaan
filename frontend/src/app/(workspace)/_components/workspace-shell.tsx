"use client";

/**
 * workspace-shell.tsx — Claude Code-style layout (the app layer composes the features):
 *   [ sessions sidebar ] [ chat (route content) ] [ document pane: PDF · LaTeX · Checks ]
 * The sidebar side is configurable (app.config → ui.sidebarPosition). On narrow
 * windows chat and document stack: the document opens as a layer over the chat.
 */

import { useEffect } from "react";
import { useParams } from "next/navigation";

import { ResizableHandle, ResizablePanel, ResizablePanelGroup } from "@/components/ui/resizable";
import { appConfig } from "@/config/app.config";
import { useMediaQuery } from "@/hooks/use-media-query";
import { DocumentPane } from "@/features/document";
import { SessionSidebar } from "@/features/sessions";
import { useWorkspace, WorkspaceProvider } from "@/features/workspace";

function ShellLayout({ children }: { children: React.ReactNode }) {
  const { sessionId } = useParams<{ sessionId?: string }>();
  const { paneOpen, setPaneOpen, selectVersion } = useWorkspace();
  const { sidebarPosition, documentPane, chat, stackedLayoutBelowPx } = appConfig.ui;
  const stacked = useMediaQuery(`(max-width: ${stackedLayoutBelowPx - 1}px)`);

  // switching session → show its latest version again
  useEffect(() => {
    selectVersion(null);
  }, [sessionId, selectVersion]);

  // stacked: the chat first, the document on demand; side by side: back to the default
  useEffect(() => {
    setPaneOpen(stacked ? false : documentPane.defaultOpen);
  }, [stacked, setPaneOpen, documentPane.defaultOpen]);

  const sidebar = <SessionSidebar activeSessionId={sessionId} side={sidebarPosition} />;
  if (stacked) {
    return (
      <div className="relative flex h-dvh w-full overflow-hidden">
        {sidebarPosition === "left" && sidebar}
        <main className="min-w-0 flex-1 overflow-hidden">{children}</main>
        {sidebarPosition === "right" && sidebar}
        {sessionId && paneOpen && (
          <div className="absolute inset-0 z-20">
            <DocumentPane sessionId={sessionId} />
          </div>
        )}
      </div>
    );
  }
  return (
    <div className="flex h-dvh w-full overflow-hidden">
      {sidebarPosition === "left" && sidebar}
      <ResizablePanelGroup orientation="horizontal" className="min-w-0 flex-1">
        <ResizablePanel id="chat" minSize={`${chat.minSizePct}%`} className="min-w-0 overflow-hidden">
          {children}
        </ResizablePanel>
        {sessionId && paneOpen && (
          <>
            <ResizableHandle />
            <ResizablePanel id="document" defaultSize={`${documentPane.defaultSizePct}%`}
                            minSize={`${documentPane.minSizePct}%`} className="min-w-0 overflow-hidden">
              <DocumentPane sessionId={sessionId} />
            </ResizablePanel>
          </>
        )}
      </ResizablePanelGroup>
      {sidebarPosition === "right" && sidebar}
    </div>
  );
}

export function WorkspaceShell({ children }: { children: React.ReactNode }) {
  return (
    <WorkspaceProvider>
      <ShellLayout>{children}</ShellLayout>
    </WorkspaceProvider>
  );
}
