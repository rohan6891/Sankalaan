"use client";

/**
 * page.tsx — Main Dashboard Page (Minimal Light Theme)
 * ===========================================================
 */

import { useState, useRef, useCallback, useEffect } from "react";
import UploadZone from "./components/UploadZone";
import StreamLog from "./components/StreamLog";
import ResultsDashboard from "./components/ResultsDashboard";

// ── Types ──────────────────────────────────────────────────────────────

type AppState = "idle" | "uploading" | "streaming" | "results" | "error";

interface FinalReport {
  task_id: string;
  extracted_abstract: string;
  claims: string[];
  tier1_matches: MatchResult[];
  tier2_matches: MatchResult[];
  /** true = no overlap above thresholds, false = high overlap, null = could not be determined */
  is_novel: boolean | null;
  final_judgement: string;
  candidates_checked?: number;
  excluded_sources?: ExcludedSource[];
  status: "completed" | "error";
  error_message?: string;
}

interface ExcludedSource {
  title: string;
  url: string | null;
  reason: string;
}

interface MatchResult {
  source_text: string;
  source_type: "tier1_macro" | "tier2_micro";
  matched_paper_title: string;
  matched_paper_abstract: string | null;
  matched_paper_url: string | null;
  similarity_score: number;
  is_flagged: boolean;
  ai_reasoning: string | null;
}

// ── API base URL ───────────────────────────────────────────────────────
const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export default function Home() {
  // ── State machine ────────────────────────────────────────────────────
  const [appState, setAppState] = useState<AppState>("idle");
  const [taskId, setTaskId] = useState<string | null>(null);
  const [logs, setLogs] = useState<string[]>([]);
  const [report, setReport] = useState<FinalReport | null>(null);
  const [errorMessage, setErrorMessage] = useState<string>("");

  // ── Refs for cleanup ─────────────────────────────────────────────────
  const eventSourceRef = useRef<EventSource | null>(null);

  // ── Cleanup EventSource on unmount or state reset ────────────────────
  const closeStream = useCallback(() => {
    if (eventSourceRef.current) {
      eventSourceRef.current.close();
      eventSourceRef.current = null;
    }
  }, []);

  useEffect(() => {
    return () => closeStream();
  }, [closeStream]);

  // ── Handle file upload ───────────────────────────────────────────────
  const handleUpload = useCallback(
    async (file: File) => {
      // Reset state for new upload (Memory Flush Guarantee)
      closeStream();
      setLogs([]);
      setReport(null);
      setErrorMessage("");
      setAppState("uploading");

      try {
        // ── POST /api/upload ─────────────────────────────────────────
        const formData = new FormData();
        formData.append("file", file);

        const uploadRes = await fetch(`${API_BASE}/api/upload`, {
          method: "POST",
          body: formData,
        });

        if (!uploadRes.ok) {
          const err = await uploadRes.json().catch(() => ({ detail: "Upload failed" }));
          throw new Error(err.detail || `Upload failed with status ${uploadRes.status}`);
        }

        const { task_id } = await uploadRes.json();
        setTaskId(task_id);
        setAppState("streaming");
        setLogs((prev) => [...prev, `[Connected] Task ID: ${task_id}`]);

        // ── Connect to SSE stream ────────────────────────────────────
        const es = new EventSource(`${API_BASE}/api/stream/${task_id}`);
        eventSourceRef.current = es;

        // Status events → append to terminal log
        es.addEventListener("status", (event: MessageEvent) => {
          try {
            const parsed = JSON.parse(event.data);
            const message = parsed.data || event.data;
            setLogs((prev) => [...prev, message]);
          } catch {
            setLogs((prev) => [...prev, event.data]);
          }
        });

        // Result event → parse final report, transition to results state
        es.addEventListener("result", (event: MessageEvent) => {
          try {
            const parsed = JSON.parse(event.data);
            const reportData: FinalReport = JSON.parse(parsed.data);
            setReport(reportData);
            setLogs((prev) => [...prev, "[✅ Analysis Complete — Rendering Results...]"]);
            setAppState("results");
          } catch (e) {
            setLogs((prev) => [...prev, `[Error parsing results: ${e}]`]);
            setAppState("error");
            setErrorMessage("Failed to parse analysis results.");
          }
          es.close();
          eventSourceRef.current = null;
        });

        // Error event from the pipeline
        es.addEventListener("error", (event: MessageEvent) => {
          try {
            if (event.data) {
              const parsed = JSON.parse(event.data);
              const errorData = JSON.parse(parsed.data || "{}");
              const msg = errorData.error_message || "Pipeline error occurred.";
              setLogs((prev) => [...prev, `[❌ Error: ${msg}]`]);
              setErrorMessage(msg);
            }
          } catch {
            setLogs((prev) => [...prev, "[❌ Connection error]"]);
            setErrorMessage("Connection to analysis server lost.");
          }
          setAppState("error");
          es.close();
          eventSourceRef.current = null;
        });

        // SSE connection error (network level)
        es.onerror = () => {
          if (es.readyState === EventSource.CLOSED) return;
          setLogs((prev) => [...prev, "[⚠️ Stream connection interrupted]"]);
        };
      } catch (err: unknown) {
        const message = err instanceof Error ? err.message : "Unknown error";
        setErrorMessage(message);
        setAppState("error");
        setLogs((prev) => [...prev, `[❌ ${message}]`]);
      }
    },
    [closeStream]
  );

  // ── Reset / New Analysis ─────────────────────────────────────────────
  const handleReset = useCallback(() => {
    closeStream();
    setAppState("idle");
    setTaskId(null);
    setLogs([]);
    setReport(null);
    setErrorMessage("");
  }, [closeStream]);

  // ── Render based on state ────────────────────────────────────────────
  return (
    <main className="hero-bg min-h-screen relative">
      <div className="relative z-10 max-w-5xl mx-auto px-4 sm:px-6 lg:px-8 py-16">
        {/* ── Header ──────────────────────────────────────────────────── */}
        <header className="text-center mb-16 animate-fade-in">
          <div className="inline-flex items-center gap-2 px-3 py-1 border border-[var(--border-subtle)] rounded bg-[var(--bg-card)] text-[var(--text-muted)] text-[10px] font-medium mb-6 tracking-widest uppercase">
            Semantic Analysis Engine v1.0
          </div>
          <h1 className="text-4xl sm:text-5xl font-bold tracking-tight mb-4 text-[var(--text-primary)]">
            Academic Plagiarism Check
          </h1>
          <p className="text-[var(--text-secondary)] text-sm max-w-xl mx-auto leading-relaxed">
            Upload a research paper to run dual-tier semantic analysis — macro abstract overlap
            detection and granular claim originality mapping powered by SPECTER2 vectors and AI.
          </p>
        </header>

        {/* ── Content Area ────────────────────────────────────────────── */}
        <div className="animate-slide-up">
          {/* Idle: Upload Zone */}
          {appState === "idle" && <UploadZone onUpload={handleUpload} />}

          {/* Uploading: Progress indicator */}
          {appState === "uploading" && (
            <div className="glass-card p-12 text-center">
              <div className="w-12 h-12 mx-auto mb-6 rounded-full border-2 border-[var(--border-subtle)] border-t-[var(--text-primary)] animate-spin" />
              <p className="text-sm font-medium text-[var(--text-primary)]">Uploading document...</p>
              <div className="progress-bar w-32 mx-auto mt-6" />
            </div>
          )}

          {/* Streaming: Terminal Log */}
          {appState === "streaming" && (
            <div className="space-y-4 max-w-3xl mx-auto">
              <div className="flex items-center justify-between px-2">
                <div className="flex items-center gap-2">
                  <div className="w-2 h-2 rounded-full bg-[var(--text-primary)] animate-pulse" />
                  <span className="text-xs font-medium text-[var(--text-primary)] uppercase tracking-wider">
                    Analysis In Progress
                  </span>
                </div>
                {taskId && (
                  <span className="text-[10px] text-[var(--text-muted)] font-mono uppercase">
                    ID: {taskId.slice(0, 8)}
                  </span>
                )}
              </div>
              <div className="progress-bar w-full" />
              <StreamLog logs={logs} />
            </div>
          )}

          {/* Results: Dashboard */}
          {appState === "results" && report && (
            <div className="space-y-8">
              <ResultsDashboard report={report} logs={logs} />
              <div className="text-center pt-8 border-t border-[var(--border-subtle)]">
                <button
                  onClick={handleReset}
                  id="new-analysis-button"
                  className="inline-flex items-center gap-2 px-6 py-3 rounded border border-[var(--border-subtle)] bg-[var(--bg-card)] text-[var(--text-primary)] text-sm font-medium hover:bg-[var(--bg-secondary)] transition-colors"
                >
                  <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 4v16m8-8H4" />
                  </svg>
                  Analyze Another Paper
                </button>
              </div>
            </div>
          )}

          {/* Error: Display with retry */}
          {appState === "error" && (
            <div className="glass-card p-8 border-red-500/20 text-center space-y-6 max-w-2xl mx-auto">
              <div className="w-12 h-12 mx-auto rounded-full bg-red-50 flex items-center justify-center">
                <svg className="w-6 h-6 text-red-500" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-2.5L13.732 4c-.77-.833-1.964-.833-2.732 0L3.732 16.5c-.77.833.192 2.5 1.732 2.5z" />
                </svg>
              </div>
              <div>
                <h2 className="text-lg font-medium text-red-500 mb-2">Analysis Failed</h2>
                <p className="text-[var(--text-secondary)] text-sm max-w-md mx-auto">
                  {errorMessage || "An unexpected error occurred during the analysis pipeline."}
                </p>
              </div>
              {logs.length > 0 && <StreamLog logs={logs} />}
              <button
                onClick={handleReset}
                id="retry-button"
                className="inline-flex items-center px-6 py-3 rounded bg-[var(--bg-secondary)] border border-[var(--border-subtle)] text-[var(--text-primary)] font-medium text-sm hover:bg-[var(--bg-card)] transition-colors"
              >
                Try Again
              </button>
            </div>
          )}
        </div>
      </div>
    </main>
  );
}
