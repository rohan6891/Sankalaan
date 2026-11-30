"use client";

/**
 * MacroResults.tsx — Tier 1 Abstract Overlap Display (Minimalist)
 * =====================================================
 * Top Section of the results dashboard. Displays the "Full Document
 * Abstract Overlap" status prominently.
 */

interface MatchResult {
  source_text: string;
  source_type: string;
  matched_paper_title: string;
  matched_paper_abstract: string | null;
  matched_paper_url: string | null;
  similarity_score: number;
  is_flagged: boolean;
  ai_reasoning: string | null;
}

interface MacroResultsProps {
  extractedAbstract: string;
  tier1Matches: MatchResult[];
}

export default function MacroResults({
  extractedAbstract,
  tier1Matches,
}: MacroResultsProps) {
  // ── Find the highest scoring match ───────────────────────────────────
  const sortedMatches = [...tier1Matches].sort(
    (a, b) => b.similarity_score - a.similarity_score
  );
  const topMatch = sortedMatches[0] || null;
  const hasCriticalFlag = tier1Matches.some((m) => m.is_flagged);
  const flaggedCount = tier1Matches.filter((m) => m.is_flagged).length;

  return (
    <section id="macro-results">
      {/* ── Header Bar ────────────────────────────────────────────────── */}
      <div className="px-6 py-4 border-b border-[var(--border-subtle)] flex items-center justify-between bg-[var(--bg-card)]">
        <div>
          <h2 className="text-sm font-semibold text-[var(--text-primary)]">
            Tier 1: Macro Abstract Overlap
          </h2>
          <p className="text-xs text-[var(--text-muted)] mt-1">
            Threshold: 85%
          </p>
        </div>

        {/* ── Status Badge ──────────────────────────────────────────── */}
        <div className={`text-xs px-2 py-1 border rounded uppercase tracking-wider font-semibold ${hasCriticalFlag ? 'border-red-200 text-red-600 bg-red-50' : 'border-[var(--border-subtle)] text-[var(--text-secondary)] bg-[var(--bg-secondary)]'}`}>
          {hasCriticalFlag ? `FLAGGED (${flaggedCount})` : 'CLEAR'}
        </div>
      </div>

      {/* ── Content ───────────────────────────────────────────────────── */}
      <div className="p-6 space-y-6">
        {/* Extracted Abstract */}
        <div>
          <h3 className="text-xs font-semibold text-[var(--text-muted)] uppercase tracking-wider mb-2">
            Uploaded Abstract
          </h3>
          <p className="text-sm text-[var(--text-secondary)] leading-relaxed p-4 bg-[var(--bg-secondary)] rounded border border-[var(--border-subtle)]">
            {extractedAbstract.length > 500
              ? extractedAbstract.slice(0, 500) + "..."
              : extractedAbstract}
          </p>
        </div>

        {/* Top Match Details */}
        {topMatch && (
          <div className="p-4 border border-[var(--border-subtle)] rounded bg-[var(--bg-card)]">
            <div className="flex items-start justify-between gap-4 mb-4">
              <div>
                <h3 className="text-xs font-semibold text-[var(--text-muted)] uppercase tracking-wider mb-1">
                  Highest Match
                </h3>
                <p className="text-sm font-medium text-[var(--text-primary)]">{topMatch.matched_paper_title}</p>
              </div>

              {/* Score */}
              <div className="text-right shrink-0">
                <div className={`text-xl font-bold ${topMatch.is_flagged ? "text-red-600" : "text-[var(--text-primary)]"}`}>
                  {(topMatch.similarity_score * 100).toFixed(1)}%
                </div>
              </div>
            </div>

            {/* Similarity Bar */}
            <div className="h-1 rounded-full bg-[var(--bg-secondary)] overflow-hidden mb-4">
              <div
                className={`h-full rounded-full ${topMatch.is_flagged ? "bg-red-600" : "bg-[var(--text-muted)]"}`}
                style={{ width: `${topMatch.similarity_score * 100}%` }}
              />
            </div>

            {/* AI Reasoning */}
            {topMatch.ai_reasoning && (
              <div className="reasoning-box">
                <div className="text-xs font-semibold text-[var(--text-muted)] uppercase tracking-wider mb-1">
                  AI Reasoning
                </div>
                <p>{topMatch.ai_reasoning}</p>
              </div>
            )}

            {/* Link */}
            {topMatch.matched_paper_url && (
              <a
                href={topMatch.matched_paper_url}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-block mt-3 text-xs font-medium text-[var(--text-muted)] hover:text-[var(--text-primary)] transition-colors underline underline-offset-2"
              >
                View Source →
              </a>
            )}
          </div>
        )}

        {/* No matches case */}
        {tier1Matches.length === 0 && (
          <div className="text-center py-6 text-[var(--text-muted)] text-sm">
            No candidates found for comparison.
          </div>
        )}
      </div>
    </section>
  );
}
