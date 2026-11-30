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
  const excluded = report.excluded_sources ?? [];

  // ── Verdict: overlap / no overlap / undetermined ─────────────────────
  const verdict =
    report.is_novel === false
      ? { label: "HIGH OVERLAP", banner: "border-red-200 bg-red-50/30", badge: "border-red-200 text-red-600 bg-red-50", text: "text-red-900" }
      : report.is_novel === null
        ? { label: "UNDETERMINED", banner: "border-amber-200 bg-amber-50/30", badge: "border-amber-200 text-amber-700 bg-amber-50", text: "text-amber-900" }
        : { label: "NO HIGH OVERLAP", banner: "border-[var(--border-subtle)] bg-[var(--bg-card)]", badge: "border-[var(--border-subtle)] text-[var(--text-secondary)] bg-[var(--bg-secondary)]", text: "text-[var(--text-primary)]" };

  return (
    <div className="space-y-8 animate-slide-up" id="results-dashboard">
      
      {/* ── AI Final Verdict Banner ───────────────────────────────────── */}
      <div className={`p-6 border rounded-lg shadow-sm ${verdict.banner}`}>
        <div className="flex items-center gap-3 mb-2">
          <div className="text-xs uppercase tracking-widest text-[var(--text-muted)] font-semibold">
            AI Verdict
          </div>
          <div className={`text-[10px] px-2 py-0.5 border rounded uppercase tracking-wider font-semibold ${verdict.badge}`}>
            {verdict.label}
          </div>
        </div>
        <p className={`text-sm md:text-base leading-relaxed ${verdict.text}`}>
          {report.final_judgement}
        </p>
        {excluded.length > 0 && (
          <div className="mt-4 pt-3 border-t border-[var(--border-subtle)] text-xs text-[var(--text-secondary)]">
            <div className="font-semibold uppercase tracking-widest text-[10px] text-[var(--text-muted)] mb-1">
              Excluded from comparison ({excluded.length})
            </div>
            <ul className="space-y-1">
              {excluded.map((source, i) => (
                <li key={i}>
                  {source.url ? (
                    <a href={source.url} target="_blank" rel="noopener noreferrer" className="underline">{source.title}</a>
                  ) : (
                    source.title
                  )}
                  {" — "}
                  {source.reason}
                </li>
              ))}
            </ul>
          </div>
        )}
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
