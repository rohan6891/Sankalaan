"use client";

/**
 * ResultsDashboard.tsx — Minimal Results View
 * ================================================
 * Assembles the final two-tiered reporting layout with an AI Judgement banner.
 */

import { useState } from "react";
import MacroResults from "./MacroResults";
import MicroResults from "./MicroResults";
import StreamLog from "./StreamLog";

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

interface FinalReport {
  task_id: string;
  extracted_abstract: string;
  claims: string[];
  tier1_matches: MatchResult[];
  tier2_matches: MatchResult[];
  is_novel: boolean;
  final_judgement: string;
  status: "completed" | "error";
  error_message?: string;
}

interface ResultsDashboardProps {
  report: FinalReport;
  logs: string[];
}

export default function ResultsDashboard({ report, logs }: ResultsDashboardProps) {
  const [showLog, setShowLog] = useState(false);

  // ── Summary statistics ───────────────────────────────────────────────
  const t1Flagged = report.tier1_matches.filter((m) => m.is_flagged).length;
  const t2Flagged = report.tier2_matches.filter((m) => m.is_flagged).length;
  const totalCandidates = report.tier1_matches.length;
  const totalFlags = t1Flagged + t2Flagged;

  const flaggedSourceTitles = new Set<string>();
  report.tier1_matches.forEach((m) => {
    if (m.is_flagged) flaggedSourceTitles.add(m.matched_paper_title);
  });
  report.tier2_matches.forEach((m) => {
    if (m.is_flagged) flaggedSourceTitles.add(m.matched_paper_title);
  });
  const uniqueFlaggedSources = flaggedSourceTitles.size;

  return (
    <div className="space-y-8 animate-slide-up" id="results-dashboard">
      
      {/* ── AI Final Verdict Banner ───────────────────────────────────── */}
      <div className={`p-6 border rounded-lg shadow-sm ${report.is_novel ? 'border-[var(--border-subtle)] bg-[var(--bg-card)]' : 'border-red-200 bg-red-50/30'}`}>
        <div className="flex items-center gap-3 mb-2">
          <div className="text-xs uppercase tracking-widest text-[var(--text-muted)] font-semibold">
            AI Verdict
          </div>
          <div className={`text-[10px] px-2 py-0.5 border rounded uppercase tracking-wider font-semibold ${report.is_novel ? 'border-[var(--border-subtle)] text-[var(--text-secondary)] bg-[var(--bg-secondary)]' : 'border-red-200 text-red-600 bg-red-50'}`}>
            {report.is_novel ? 'NOVEL' : 'HIGH OVERLAP'}
          </div>
        </div>
        <p className={`text-sm md:text-base leading-relaxed ${report.is_novel ? 'text-[var(--text-primary)]' : 'text-red-900'}`}>
          {report.final_judgement}
        </p>
      </div>

      {/* ── Minimal Summary Stats ──────────────────────────────────────── */}
      <div className="grid grid-cols-2 md:grid-cols-5 gap-4">
        <div className="p-5 border border-[var(--border-subtle)] rounded-lg bg-[var(--bg-card)] shadow-sm flex flex-col justify-center">
          <div className="text-[10px] text-[var(--text-muted)] font-semibold uppercase tracking-widest mb-1">Claims</div>
          <div className="text-2xl font-bold text-[var(--text-primary)]">{report.claims.length}</div>
        </div>
        <div className="p-5 border border-[var(--border-subtle)] rounded-lg bg-[var(--bg-card)] shadow-sm flex flex-col justify-center">
          <div className="text-[10px] text-[var(--text-muted)] font-semibold uppercase tracking-widest mb-1">Papers Scanned</div>
          <div className="text-2xl font-bold text-[var(--text-primary)]">{totalCandidates}</div>
        </div>
        <div className="p-5 border border-[var(--border-subtle)] rounded-lg bg-[var(--bg-card)] shadow-sm flex flex-col justify-center">
          <div className="text-[10px] text-[var(--text-muted)] font-semibold uppercase tracking-widest mb-1">Flagged Sources</div>
          <div className={`text-2xl font-bold ${uniqueFlaggedSources > 0 ? 'text-red-600' : 'text-[var(--text-primary)]'}`}>{uniqueFlaggedSources}</div>
        </div>
        <div className="p-5 border border-[var(--border-subtle)] rounded-lg bg-[var(--bg-card)] shadow-sm flex flex-col justify-center">
          <div className="text-[10px] text-[var(--text-muted)] font-semibold uppercase tracking-widest mb-1">Macro Flags</div>
          <div className={`text-2xl font-bold ${t1Flagged > 0 ? 'text-red-600' : 'text-[var(--text-primary)]'}`}>{t1Flagged}</div>
        </div>
        <div className="p-5 border border-[var(--border-subtle)] rounded-lg bg-[var(--bg-card)] shadow-sm flex flex-col justify-center">
          <div className="text-[10px] text-[var(--text-muted)] font-semibold uppercase tracking-widest mb-1">Micro Flags</div>
          <div className={`text-2xl font-bold ${t2Flagged > 0 ? 'text-red-600' : 'text-[var(--text-primary)]'}`}>{t2Flagged}</div>
        </div>
      </div>

      {/* ── Top Section: Macro Results (Tier 1) ────────────────────────── */}
      <div className="border border-[var(--border-subtle)] rounded-lg bg-[var(--bg-card)] overflow-hidden">
        <MacroResults
          extractedAbstract={report.extracted_abstract}
          tier1Matches={report.tier1_matches}
        />
      </div>

      {/* ── Bottom Section: Micro Results (Tier 2) ─────────────────────── */}
      <div className="border border-[var(--border-subtle)] rounded-lg bg-[var(--bg-card)] overflow-hidden">
        <MicroResults claims={report.claims} tier2Matches={report.tier2_matches} />
      </div>

      {/* ── Collapsible Pipeline Log ───────────────────────────────────── */}
      <div className="border border-[var(--border-subtle)] rounded bg-[var(--bg-card)] overflow-hidden">
        <button
          onClick={() => setShowLog(!showLog)}
          className="w-full px-4 py-3 flex items-center justify-between text-xs uppercase tracking-wider text-[var(--text-muted)] hover:text-[var(--text-primary)] transition-colors"
          id="toggle-pipeline-log"
        >
          <span>Pipeline Log ({logs.length})</span>
          <span>{showLog ? "−" : "+"}</span>
        </button>

        {showLog && (
          <div className="border-t border-[var(--border-subtle)] p-4">
            <StreamLog logs={logs} />
          </div>
        )}
      </div>
    </div>
  );
}
