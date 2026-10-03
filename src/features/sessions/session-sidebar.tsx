"use client";

import { PanelLeftClose, PanelLeftOpen, PanelRightClose, PanelRightOpen, Plus } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";

import { IconButton } from "@/components/common/icon-button";
import { ThemeToggle } from "@/components/common/theme-toggle";
import { Button } from "@/components/ui/button";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Skeleton } from "@/components/ui/skeleton";
import { appConfig } from "@/config/app.config";
import { useJournals } from "@/hooks/use-catalog";
import { useMediaQuery } from "@/hooks/use-media-query";
import { useSessions } from "@/hooks/use-sessions";
import { cn } from "@/lib/utils";
import { DeleteSessionDialog, RenameSessionDialog } from "@/features/sessions/session-dialogs";
import { SessionItem } from "@/features/sessions/session-item";
import { SystemStatus } from "@/features/sessions/system-status";
import type { Session } from "@/types/api";

interface Props {
  activeSessionId?: string;
  side: "left" | "right";
}

export function SessionSidebar({ activeSessionId, side }: Props) {
  const router = useRouter();
  const { sessions, isLoading, rename, remove } = useSessions();
  const { describe } = useJournals();
  // narrow windows start with the rail; once the user toggles, their choice wins
  const narrow = useMediaQuery(`(max-width: ${appConfig.ui.sidebarAutoCollapseBelowPx - 1}px)`);
  const [userCollapsed, setCollapsed] = useState<boolean | null>(null);
  const collapsed = userCollapsed ?? narrow;
  const [renaming, setRenaming] = useState<Session | null>(null);
  const [deleting, setDeleting] = useState<Session | null>(null);

  const CollapseIcon = side === "left" ? (collapsed ? PanelLeftOpen : PanelLeftClose) : (collapsed ? PanelRightOpen : PanelRightClose);
  const border = side === "left" ? "border-r" : "border-l";

  if (collapsed) {
    return (
      <aside className={cn("flex w-12 shrink-0 flex-col items-center gap-2 bg-sidebar py-2", border)}>
        <IconButton label="Expand sidebar" side="right" onClick={() => setCollapsed(false)}><CollapseIcon /></IconButton>
        <IconButton label="New paper" side="right" onClick={() => router.push("/")}><Plus /></IconButton>
      </aside>
    );
  }

  return (
    <aside style={{ width: appConfig.ui.sidebarWidthPx }} className={cn("flex shrink-0 flex-col bg-sidebar text-sidebar-foreground", border)}>
      {/* the toggle sits where the collapsed rail's toggle is, so it doesn't jump */}
      <header className={cn("flex h-12 items-center px-2", side === "left" ? "justify-start" : "justify-end")}>
        <IconButton label="Collapse sidebar" side={side === "left" ? "right" : "left"} onClick={() => setCollapsed(true)}><CollapseIcon /></IconButton>
      </header>
      <div className="px-3 pb-2">
        <Button variant="outline" className="w-full justify-start" onClick={() => router.push("/")}>
          <Plus /> New paper
        </Button>
      </div>
      <p className="px-4 pt-2 pb-1 font-mono text-[11px] tracking-wide text-muted-foreground uppercase">Papers</p>
      <ScrollArea className="min-h-0 flex-1 px-2">
        <nav className="flex flex-col gap-0.5 pb-2" aria-label="Sessions">
          {isLoading && Array.from({ length: 4 }, (_, i) => <Skeleton key={i} className="mx-1 h-11" />)}
          {!isLoading && sessions.length === 0 && (
            <p className="px-2 py-6 text-center text-xs text-muted-foreground">No papers yet.</p>
          )}
          {sessions.map((session) => (
            <SessionItem
              key={session.id}
              session={session}
              journalName={describe({ journalId: session.journal_id, articleType: session.article_type }).journal?.name}
              active={session.id === activeSessionId}
              onRename={() => setRenaming(session)}
              onDelete={() => setDeleting(session)}
            />
          ))}
        </nav>
      </ScrollArea>
      <footer className="flex items-end justify-between gap-2 border-t p-3">
        <SystemStatus />
        <ThemeToggle />
      </footer>

      <RenameSessionDialog
        session={renaming}
        onClose={() => setRenaming(null)}
        onSave={async (title) => {
          await rename(renaming!.id, title);
          setRenaming(null);
        }}
      />
      <DeleteSessionDialog
        session={deleting}
        onClose={() => setDeleting(null)}
        onConfirm={async () => {
          const target = deleting!;
          setDeleting(null);
          await remove(target.id);
          toast.success(`Deleted “${target.title}”`);
          if (target.id === activeSessionId) router.push("/");
        }}
      />
    </aside>
  );
}
