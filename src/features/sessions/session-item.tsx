"use client";

import { MoreHorizontal, Pencil, Trash2 } from "lucide-react";
import Link from "next/link";

import { StatusIcon, statusLabel } from "@/components/common/status-icon";
import { Button } from "@/components/ui/button";
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger } from "@/components/ui/dropdown-menu";
import { timeAgo } from "@/lib/format";
import { cn } from "@/lib/utils";
import type { Session } from "@/types/api";

interface Props {
  session: Session;
  journalName?: string;
  active: boolean;
  onRename: () => void;
  onDelete: () => void;
}

export function SessionItem({ session, journalName, active, onRename, onDelete }: Props) {
  return (
    <div className={cn("group relative rounded-lg", active ? "bg-sidebar-accent" : "hover:bg-sidebar-accent/60")}>
      <Link href={`/s/${session.id}`} className="flex flex-col gap-0.5 px-2.5 py-2 pr-8" title={statusLabel(session.status)}>
        <span className="flex items-center gap-2">
          <StatusIcon status={session.status} />
          <span className="truncate text-sm">{session.title}</span>
        </span>
        <span className="truncate pl-5.5 font-mono text-[11px] text-muted-foreground">
          {journalName ?? session.journal_id} · {timeAgo(session.updated_at)}
        </span>
      </Link>
      <DropdownMenu>
        {/* shown on hover, keyboard focus, and always on touch screens (no hover there) */}
        <DropdownMenuTrigger
          render={<Button variant="ghost" size="icon-xs" aria-label="Session actions"
                          className="absolute top-2 right-1.5 opacity-0 group-hover:opacity-100 focus-visible:opacity-100 data-[popup-open]:opacity-100 [@media(hover:none)]:opacity-100" />}
        >
          <MoreHorizontal />
        </DropdownMenuTrigger>
        <DropdownMenuContent align="end">
          <DropdownMenuItem onClick={onRename}><Pencil /> Rename</DropdownMenuItem>
          <DropdownMenuItem onClick={onDelete}><Trash2 /> Delete</DropdownMenuItem>
        </DropdownMenuContent>
      </DropdownMenu>
    </div>
  );
}
