"use client";

import Editor, { loader, type OnMount } from "@monaco-editor/react";
import { CircleAlert, FileCode, LoaderCircle, Play, RotateCcw } from "lucide-react";
import { useRef, useState } from "react";
import { toast } from "sonner";

import { EmptyState } from "@/components/common/empty-state";
import { IconButton } from "@/components/common/icon-button";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { appConfig } from "@/config/app.config";
import { refreshSession } from "@/hooks/use-sessions";
import { useVersionTex } from "@/hooks/use-version-content";
import { versionsApi } from "@/lib/api";
import { useTheme } from "@/hooks/use-theme";
import type { DocumentVersion, LatexDiagnostics } from "@/types/api";

loader.config({ paths: { vs: appConfig.editor.monacoBasePath } }); // same origin — works offline, no third party

interface Props {
  sessionId: string;
  version: DocumentVersion;
  /** Called with the new EDITED version after a compile. */
  onCompiled: (version: DocumentVersion, compiled: boolean) => void;
}

/** LaTeX of a version; edits are compiled into a NEW version (versions are immutable). */
export function TexEditor({ sessionId, version, onCompiled }: Props) {
  const { data: source, isLoading } = useVersionTex(sessionId, version);
  const { theme } = useTheme();
  const [draft, setDraft] = useState<string | null>(null); // null = unchanged
  const [compiling, setCompiling] = useState(false);
  const [diagnostics, setDiagnostics] = useState<LatexDiagnostics | null>(null);
  const editorRef = useRef<Parameters<OnMount>[0] | null>(null);

  if (!version.artifacts.tex) {
    return <EmptyState icon={<FileCode />} title="No LaTeX yet" description="The original upload gets LaTeX once the agent formats it." />;
  }
  if (isLoading || source === undefined) return <Skeleton className="m-4 h-[calc(100%-2rem)]" />;

  const dirty = draft !== null && draft !== source;

  async function compile() {
    setCompiling(true);
    try {
      const result = await versionsApi.recompile(sessionId, draft ?? source!, version.id);
      setDraft(null);
      setDiagnostics(result.compiled ? null : result.diagnostics);
      await refreshSession(sessionId);
      onCompiled(result.version, result.compiled);
      if (result.compiled) toast.success(`Compiled as version ${result.version.number}`);
      else toast.error(`Version ${result.version.number} saved, but it did not compile: ${result.summary}`);
    } catch (error) {
      toast.error((error as Error).message);
    } finally {
      setCompiling(false);
    }
  }

  return (
    <div className="flex h-full flex-col">
      <div className="flex h-10 shrink-0 items-center justify-between border-b px-3">
        <span className="font-mono text-[11px] text-muted-foreground">
          paper.tex · V{version.number}{dirty && " · edited (not compiled)"}
        </span>
        <div className="flex items-center gap-1">
          {dirty && <IconButton label="Discard edits" onClick={() => setDraft(null)}><RotateCcw /></IconButton>}
          <Button size="sm" onClick={compile} disabled={compiling}>
            {compiling ? <LoaderCircle className="animate-spin" /> : <Play />} Compile
          </Button>
        </div>
      </div>
      {diagnostics && diagnostics.errors.length > 0 && (
        <ul className="max-h-28 shrink-0 overflow-y-auto border-b px-3 py-2 font-mono text-xs">
          {diagnostics.errors.map((error, i) => (
            <li key={i}>
              <button
                type="button"
                className="flex gap-2 text-left hover:underline"
                onClick={() => error.line && editorRef.current?.revealLineInCenter(error.line)}
              >
                <CircleAlert className="mt-0.5 size-3 shrink-0" />
                {error.line ? `Line ${error.line}: ` : ""}{error.message}
              </button>
            </li>
          ))}
        </ul>
      )}
      <div className="min-h-0 flex-1">
        <Editor
          key={version.id}
          language={appConfig.editor.language}
          value={draft ?? source}
          onChange={(value) => setDraft(value ?? "")}
          onMount={(editor) => { editorRef.current = editor; }}
          theme={appConfig.editor.themes[theme]}
          options={{
            fontSize: appConfig.editor.fontSize,
            wordWrap: appConfig.editor.wordWrap,
            minimap: { enabled: false },
            scrollBeyondLastLine: false,
            padding: { top: 12 },
            fontFamily: "var(--font-geist-mono), monospace",
          }}
        />
      </div>
    </div>
  );
}
