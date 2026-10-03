"use client";

import { useEffect, useState, Suspense } from "react";
import { useSearchParams } from "next/navigation";
import { ResizableHandle, ResizablePanel, ResizablePanelGroup } from "@/components/ui/resizable";
import Editor from "@monaco-editor/react";
import { Play, Settings, Upload, FileText } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { useAgentWebSocket } from "@/hooks/useAgentWebSocket";
import { getSession, getArtifactUrl } from "@/lib/api";
import { SessionState } from "@/types/formatting";
import { appConfig } from "@/config/app.config";

const { outputsBucket } = appConfig.storage;
const { editor } = appConfig.ui;

function WorkspaceContent() {
  const searchParams = useSearchParams();
  const sessionId = searchParams.get("sessionId");
  
  const [session, setSession] = useState<SessionState | null>(null);
  const [rawText, setRawText] = useState("");
  const [userInstructions, setUserInstructions] = useState("");
  const [latexSource, setLatexSource] = useState("% Generated LaTeX will appear here");
  const [pdfUrl, setPdfUrl] = useState<string | null>(null);
  
  const { isConnected, logs, triggerFormat } = useAgentWebSocket(sessionId || "");

  // Load session state
  useEffect(() => {
    if (!sessionId) return;
    getSession(sessionId).then(data => {
      setSession(data);
      if (data.current_latex) setLatexSource(data.current_latex);
      if (data.current_pdf_key) {
        getArtifactUrl(outputsBucket, data.current_pdf_key).then(setPdfUrl);
      }
    }).catch(console.error);
  }, [sessionId]);

  // Listen for agent completion
  useEffect(() => {
    const handleResult = async (e: Event) => {
      const payload = (e as CustomEvent).detail;
      if (payload.latex_source) setLatexSource(payload.latex_source);
      if (payload.pdf_key) {
        const url = await getArtifactUrl(outputsBucket, payload.pdf_key);
        setPdfUrl(url);
      }
    };
    window.addEventListener("agent-result", handleResult);
    return () => window.removeEventListener("agent-result", handleResult);
  }, []);

  const handleFormat = () => {
    if (!rawText.trim()) return alert("Please enter some raw text to format.");
    triggerFormat(rawText, session?.journal_id, session?.article_type, userInstructions);
  };

  if (!sessionId) return <div className="p-8 text-center text-red-500">No session ID provided.</div>;

  return (
    <div className="flex h-screen w-full bg-background text-foreground overflow-hidden">
      {/* Sidebar */}
      <div className="w-12 border-r border-border bg-muted/20 flex flex-col items-center py-4 gap-6 shrink-0">
        <button className="p-2 text-foreground bg-muted/50 rounded-md" title="Workspace">
          <FileText size={18} />
        </button>
        <div className="flex-1" />
        <div className={`w-2 h-2 rounded-full ${isConnected ? 'bg-green-500' : 'bg-red-500'} mb-2`} title={isConnected ? "Agent Connected" : "Agent Disconnected"} />
        <button className="p-2 text-muted-foreground hover:text-foreground rounded-md transition-colors" title="Settings">
          <Settings size={18} />
        </button>
      </div>

      <ResizablePanelGroup orientation="horizontal" className="flex-1">
        
        {/* Left Column: Control & Agent Stream */}
        <ResizablePanel defaultSize={25} minSize={20}>
          <div className="h-full flex flex-col border-r border-border bg-card">
            <div className="p-3 text-xs font-semibold uppercase tracking-widest text-muted-foreground border-b border-border flex justify-between items-center bg-muted/10">
              Agent Control
              <Badge variant="outline">{session?.journal_id || "Loading..."}</Badge>
            </div>
            
            <div className="flex-1 flex flex-col p-4 gap-4 overflow-y-auto">
              <div className="space-y-2 flex-1">
                <label className="text-xs font-semibold text-foreground">Raw Manuscript Text</label>
                <textarea 
                  className="w-full h-full min-h-[200px] p-3 text-sm bg-background border border-border rounded-md resize-none focus:outline-none focus:ring-1 focus:ring-primary"
                  placeholder="Paste your raw, unformatted text here..."
                  value={rawText}
                  onChange={(e) => setRawText(e.target.value)}
                />
              </div>

              <div className="space-y-2">
                <label className="text-xs font-semibold text-foreground">Custom Instructions (Optional)</label>
                <textarea 
                  className="w-full h-20 p-2 text-xs bg-background border border-border rounded-md resize-none focus:outline-none focus:ring-1 focus:ring-primary"
                  placeholder="E.g., Make sure the methodology section is highly detailed."
                  value={userInstructions}
                  onChange={(e) => setUserInstructions(e.target.value)}
                />
              </div>

              <button 
                onClick={handleFormat}
                disabled={!isConnected}
                className="w-full py-2.5 bg-primary text-primary-foreground font-semibold rounded-md flex items-center justify-center gap-2 hover:bg-primary/90 transition-colors disabled:opacity-50"
              >
                <Play size={16} /> Execute Formatting Agent
              </button>
            </div>

            {/* Agent Stream Log */}
            <div className="h-1/3 border-t border-border flex flex-col bg-background/50">
              <div className="px-3 py-2 text-[10px] font-semibold uppercase tracking-widest text-muted-foreground border-b border-border bg-muted/20">
                Agent Log Stream
              </div>
              <div className="flex-1 p-3 overflow-y-auto font-mono text-[11px] space-y-1.5">
                {logs.length === 0 ? (
                  <div className="text-muted-foreground/50 italic">Waiting for agent execution...</div>
                ) : (
                  logs.map((log, i) => (
                    <div key={i} className="flex gap-2">
                      <span className="text-muted-foreground/40 shrink-0">{String(i+1).padStart(2, '0')}</span>
                      <span className={
                        log.type === 'error' ? 'text-destructive' :
                        log.type === 'complete' ? 'text-green-500' :
                        log.type === 'warning' ? 'text-yellow-500' :
                        'text-foreground/80'
                      }>
                        [{log.type}] {log.text}
                      </span>
                    </div>
                  ))
                )}
              </div>
            </div>
          </div>
        </ResizablePanel>

        <ResizableHandle withHandle className="bg-border w-1" />

        {/* Center Column: LaTeX Editor */}
        <ResizablePanel defaultSize={35} minSize={20}>
          <div className="h-full flex flex-col bg-background">
            <div className="flex items-center border-b border-border bg-card px-4 py-2 justify-between">
              <div className="text-[11px] font-mono text-foreground">
                output.tex
              </div>
              <Badge variant="secondary" className="text-[10px]">
                Monaco Editor
              </Badge>
            </div>
            <div className="flex-1">
              <Editor
                height="100%"
                defaultLanguage={editor.language}
                value={latexSource}
                onChange={(val) => setLatexSource(val || "")}
                theme={editor.theme}
                options={{
                  minimap: { enabled: false },
                  fontSize: editor.fontSize,
                  fontFamily: "var(--font-geist-mono), monospace",
                  wordWrap: editor.wordWrap,
                  padding: { top: 16 },
                }}
              />
            </div>
          </div>
        </ResizablePanel>

        <ResizableHandle withHandle className="bg-border w-1" />

        {/* Right Column: PDF Viewer */}
        <ResizablePanel defaultSize={40} minSize={30}>
          <div className="h-full flex flex-col bg-muted/10">
            <div className="flex items-center justify-between border-b border-border bg-card px-4 py-2">
              <span className="text-xs font-semibold uppercase tracking-widest text-foreground">
                Compiled Output (PDF)
              </span>
              <button className="text-[10px] px-2 py-1 bg-foreground text-background rounded font-semibold flex items-center gap-1">
                <Upload size={12} /> Download PDF
              </button>
            </div>
            
            <div className="flex-1 bg-zinc-900/50 flex items-center justify-center p-4">
              {pdfUrl ? (
                <iframe 
                  src={`${pdfUrl}#toolbar=0`} 
                  className="w-full h-full rounded-md shadow-2xl bg-white"
                  title="Compiled PDF"
                />
              ) : (
                <div className="text-center text-muted-foreground flex flex-col items-center gap-3">
                  <FileText size={48} className="opacity-20" />
                  <p className="text-sm">No PDF compiled yet.</p>
                  <p className="text-xs opacity-60">Run the Formatting Agent to generate output.</p>
                </div>
              )}
            </div>
          </div>
        </ResizablePanel>

      </ResizablePanelGroup>
    </div>
  );
}

export default function WorkspacePage() {
  return (
    <Suspense fallback={<div className="p-8 text-center">Loading workspace...</div>}>
      <WorkspaceContent />
    </Suspense>
  );
}
