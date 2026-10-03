"use client";

import { FileCode, FileText, ListChecks, PanelRightClose, type LucideIcon } from "lucide-react";

import { EmptyState } from "@/components/common/empty-state";
import { IconButton } from "@/components/common/icon-button";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useSession } from "@/hooks/use-sessions";
import { useWorkspace, type PaneTab } from "@/features/workspace";
import { ChecksPanel } from "@/features/document/checks-panel";
import { DownloadMenu } from "@/features/document/download-menu";
import { PdfViewer } from "@/features/document/pdf-viewer";
import { TexEditor } from "@/features/document/tex-editor";
import { VersionSelect } from "@/features/document/version-select";

const TABS: { id: PaneTab; label: string; icon: LucideIcon }[] = [
  { id: "pdf", label: "PDF", icon: FileText },
  { id: "latex", label: "LaTeX", icon: FileCode },
  { id: "checks", label: "Checks", icon: ListChecks },
];

/** Right pane: one version of the paper — PDF preview, editable LaTeX, validation. */
export function DocumentPane({ sessionId }: { sessionId: string }) {
  const { versions } = useSession(sessionId);
  const { selectedVersionId, selectVersion, paneTab, setPaneTab, setPaneOpen } = useWorkspace();
  const version = versions.find((v) => v.id === selectedVersionId) ?? versions.at(-1);

  return (
    <div className="flex h-full min-h-0 flex-col border-l bg-background">
      <header className="@container flex h-12 shrink-0 items-center justify-between gap-2 border-b px-2">
        <div className="flex min-w-0 items-center gap-1">
          {version && <VersionSelect versions={versions} selected={version} onSelect={selectVersion} />}
          <Tabs value={paneTab} onValueChange={(value) => setPaneTab(value as PaneTab)} className="shrink-0">
            <TabsList>
              {TABS.map(({ id, label, icon: Icon }) => (
                // labels show when the pane is wide enough (container query on the header)
                <TabsTrigger key={id} value={id} aria-label={label} title={label}>
                  <Icon /> <span className="hidden @xs:inline">{label}</span>
                </TabsTrigger>
              ))}
            </TabsList>
          </Tabs>
        </div>
        <div className="flex shrink-0 items-center gap-1">
          {version && <DownloadMenu sessionId={sessionId} version={version} />}
          <IconButton label="Close document" onClick={() => setPaneOpen(false)}><PanelRightClose /></IconButton>
        </div>
      </header>
      <div className="min-h-0 flex-1">
        {!version && <EmptyState icon={<FileText />} title="No paper yet" description="Attach your paper in the chat to begin." />}
        {version && paneTab === "pdf" && <PdfViewer sessionId={sessionId} version={version} />}
        {version && paneTab === "latex" && (
          <TexEditor
            key={version.id}
            sessionId={sessionId}
            version={version}
            onCompiled={(created, compiled) => {
              selectVersion(created.id);
              if (compiled) setPaneTab("pdf");
            }}
          />
        )}
        {version && paneTab === "checks" && <ChecksPanel sessionId={sessionId} version={version} />}
      </div>
    </div>
  );
}
