"use client";

import { Download, FileCode, FileText, FileType, FileUp } from "lucide-react";

import { Button } from "@/components/ui/button";
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger } from "@/components/ui/dropdown-menu";
import { versionsApi } from "@/lib/api";
import type { DocumentVersion } from "@/types/api";

/** Downloads of the selected version — DOCX is converted from that version's LaTeX. */
export function DownloadMenu({ sessionId, version }: { sessionId: string; version: DocumentVersion }) {
  const { artifacts } = version;
  const items = [
    { label: "PDF", icon: FileText, href: artifacts.pdf && versionsApi.fileUrl(sessionId, version.id, "pdf", true) },
    { label: "Word (DOCX)", icon: FileType, href: artifacts.tex && versionsApi.docxUrl(sessionId, version.id) },
    { label: "LaTeX source", icon: FileCode, href: artifacts.tex && versionsApi.fileUrl(sessionId, version.id, "tex", true) },
    { label: "Original upload", icon: FileUp, href: artifacts.source && versionsApi.fileUrl(sessionId, version.id, "source", true) },
  ].filter((item) => item.href);

  return (
    <DropdownMenu>
      <DropdownMenuTrigger render={<Button variant="ghost" size="sm" aria-label="Download" disabled={items.length === 0} />}>
        {/* the label hides when the pane is narrow (container query on the pane header) */}
        <Download /> <span className="hidden @md:inline">Download</span>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end">
        {items.map(({ label, icon: Icon, href }) => (
          <DropdownMenuItem key={label} render={<a href={href} download />}>
            <Icon /> {label}
          </DropdownMenuItem>
        ))}
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
