"use client";

/**
 * StreamLog.tsx — Terminal-Style Live Log Display (Minimalist)
 * =================================================
 */

import { useEffect, useRef } from "react";

interface StreamLogProps {
  logs: string[];
}

export default function StreamLog({ logs }: StreamLogProps) {
  const scrollRef = useRef<HTMLDivElement>(null);

  // ── Auto-scroll to bottom on new log entries ─────────────────────────
  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [logs]);

  // ── Colorize log entries ─────────────────────────────────────────────
  const getLineColor = (line: string): string => {
    if (line.includes("✅") || line.includes("Complete")) return "text-[var(--text-primary)]";
    if (line.includes("❌") || line.includes("Error") || line.includes("Failed")) return "text-red-500";
    if (line.includes("⚠️")) return "text-orange-500";
    if (line.includes("Connected") || line.includes("Task ID")) return "text-[var(--text-primary)]";
    return "text-[var(--text-secondary)]";
  };

  return (
    <div id="stream-log">
      {/* ── Terminal Chrome ─────────────────────────────────────────── */}
      <div className="flex items-center gap-2 px-4 py-2 border-b border-[var(--border-subtle)] bg-[var(--bg-secondary)]">
        <div className="flex gap-1.5">
          <div className="w-2.5 h-2.5 rounded-full bg-red-400" />
          <div className="w-2.5 h-2.5 rounded-full bg-yellow-400" />
          <div className="w-2.5 h-2.5 rounded-full bg-green-400" />
        </div>
        <span className="flex-1 text-center text-[10px] text-[var(--text-muted)] font-mono uppercase tracking-widest">
          analysis-pipeline — live
        </span>
      </div>

      {/* ── Log Content ────────────────────────────────────────────── */}
      <div
        ref={scrollRef}
        className="terminal-log p-4 border-0 rounded-none max-h-[350px]"
      >
        {logs.length === 0 ? (
          <div className="text-[var(--text-muted)] italic">
            Waiting for pipeline events...
          </div>
        ) : (
          logs.map((line, index) => (
            <div
              key={index}
              className={`flex gap-3 py-0.5 animate-fade-in ${getLineColor(line)}`}
              style={{ animationDelay: `${Math.min(index * 30, 300)}ms` }}
            >
              {/* Line number */}
              <span className="text-[var(--text-muted)] select-none w-6 text-right shrink-0 text-xs leading-[1.6]">
                {String(index + 1).padStart(2, "0")}
              </span>

              {/* Separator */}
              <span className="text-[var(--text-muted)] select-none">│</span>

              {/* Content */}
              <span className="break-words">{line}</span>
            </div>
          ))
        )}

        {/* ── Blinking cursor ─────────────────────────────────────── */}
        {logs.length > 0 && (
          <div className="flex gap-3 py-0.5 mt-1">
            <span className="text-[var(--text-muted)] select-none w-6 text-right shrink-0 text-xs leading-[1.6]">
              {String(logs.length + 1).padStart(2, "0")}
            </span>
            <span className="text-[var(--text-muted)] select-none">│</span>
            <span className="terminal-cursor text-[var(--text-primary)]">$</span>
          </div>
        )}
      </div>
    </div>
  );
}
