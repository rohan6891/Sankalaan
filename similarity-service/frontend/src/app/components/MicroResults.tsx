"use client";

/**
 * MicroResults.tsx — Tier 2 Granular Claim Overlap Matrix (Minimalist)
 * =========================================================
 * Bottom Section of the results dashboard. Displays the "Granular Claim
 * Overlap Matrix" in an interactive data grid.
 */

import React, { useState } from "react";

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

interface MicroResultsProps {
  claims: string[];
  tier2Matches: MatchResult[];
}

export default function MicroResults({ claims, tier2Matches }: MicroResultsProps) {
  const [expandedRow, setExpandedRow] = useState<string | null>(null);

  const flaggedCount = tier2Matches.filter((m) => m.is_flagged).length;
  const totalClaims = claims.length;

  return (
    <section id="micro-results">
      {/* ── Header Bar ────────────────────────────────────────────────── */}
      <div className="px-6 py-4 border-b border-[var(--border-subtle)] bg-[var(--bg-card)] flex items-center justify-between">
        <div>
          <h2 className="text-sm font-semibold text-[var(--text-primary)]">
            Tier 2: Granular Claim Overlap Matrix
          </h2>
          <p className="text-xs text-[var(--text-muted)] mt-1">
            Threshold: 80% • {totalClaims} claims analyzed
          </p>
        </div>

        {/* Summary badges */}
        <div className="flex items-center gap-2">
          {flaggedCount > 0 && (
            <span className="text-[10px] px-2 py-0.5 border rounded font-semibold uppercase tracking-wider border-red-200 text-red-600 bg-red-50">
              {flaggedCount} FLAGGED
            </span>
          )}
          <span className="text-[10px] px-2 py-0.5 border rounded font-semibold uppercase tracking-wider border-[var(--border-subtle)] text-[var(--text-secondary)] bg-[var(--bg-secondary)]">
            {totalClaims - flaggedCount} CLEAR
          </span>
        </div>
      </div>

      {/* ── Data Grid ─────────────────────────────────────────────────── */}
      <div className="overflow-x-auto bg-[var(--bg-card)]">
        {tier2Matches.length === 0 ? (
          <div className="text-center py-10 text-[var(--text-muted)] text-sm">
            No candidate papers found for claim comparison.
          </div>
        ) : (
          <table className="data-grid w-full">
            <thead>
              <tr>
                <th style={{ width: "5%" }}>#</th>
                <th style={{ width: "45%" }}>Extracted Claim</th>
                <th style={{ width: "10%", textAlign: "center" }}>Score</th>
                <th style={{ width: "40%" }}>AI Reasoning</th>
              </tr>
            </thead>
            <tbody>
              {Object.entries(
                tier2Matches.reduce((acc, match) => {
                  const title = match.matched_paper_title;
                  if (!acc[title]) acc[title] = [];
                  acc[title].push(match);
                  return acc;
                }, {} as Record<string, MatchResult[]>)
              )
                .sort((a, b) => b[1].length - a[1].length) // Sort by number of matched claims
                .map(([paperTitle, matches], groupIndex) => {
                  const firstMatch = matches[0];

                  return (
                    <React.Fragment key={groupIndex}>
                      {/* ── Group Header: Matched Paper ── */}
                      <tr className="bg-[var(--bg-secondary)] border-y border-[var(--border-subtle)]">
                        <td colSpan={4} className="py-4 px-4">
                          <div className="flex items-start justify-between gap-6">
                            <div>
                              <div className="flex items-center gap-3 mb-1">
                                <h3 className="font-semibold text-[var(--text-primary)]">
                                  {paperTitle}
                                </h3>
                                <span className="text-[10px] px-2 py-0.5 rounded-full border border-[var(--border-subtle)] bg-[var(--bg-card)] text-[var(--text-secondary)] uppercase tracking-wider font-semibold">
                                  {matches.length} Claim{matches.length !== 1 ? "s" : ""} Matched
                                </span>
                              </div>
                              {firstMatch.matched_paper_abstract && (
                                <p className="text-xs text-[var(--text-muted)] line-clamp-2 leading-relaxed max-w-4xl">
                                  {firstMatch.matched_paper_abstract}
                                </p>
                              )}
                            </div>
                            {firstMatch.matched_paper_url && (
                              <div className="shrink-0">
                                <a
                                  href={firstMatch.matched_paper_url}
                                  target="_blank"
                                  rel="noopener noreferrer"
                                  className="inline-block text-xs font-medium px-3 py-1.5 border border-[var(--border-subtle)] rounded hover:bg-[var(--bg-card)] hover:text-[var(--text-primary)] text-[var(--text-muted)] transition-colors"
                                >
                                  View Source ↗
                                </a>
                              </div>
                            )}
                          </div>
                        </td>
                      </tr>

                      {/* ── Group Rows: Individual Claims ── */}
                      {matches.map((match, matchIndex) => {
                        // Create a unique index for expanding rows
                        const rowKey = `${groupIndex}-${matchIndex}`;
                        const isExpanded = expandedRow === rowKey;
                        const score = (match.similarity_score * 100).toFixed(1);

                        return (
                          <tr
                            key={rowKey}
                            className="cursor-pointer hover:bg-[var(--bg-secondary)] transition-colors"
                            onClick={() =>
                              setExpandedRow(isExpanded ? null : (rowKey as any))
                            }
                          >
                            {/* Column 1: Index */}
                            <td className="text-center align-top pt-4">
                              <span className="text-xs text-[var(--text-muted)] font-mono">
                                {matchIndex + 1}
                              </span>
                            </td>

                            {/* Column 2: Extracted Claim */}
                            <td className="align-top pt-4">
                              <p
                                className={`text-sm leading-relaxed text-[var(--text-primary)] ${
                                  isExpanded ? "" : "line-clamp-3"
                                }`}
                              >
                                {match.source_text}
                              </p>
                            </td>

                            {/* Column 3: Score + Badge */}
                            <td className="text-center align-top pt-4">
                              <div className="inline-flex flex-col items-center gap-1">
                                <span
                                  className={`text-lg font-bold ${
                                    match.is_flagged
                                      ? "text-red-600"
                                      : "text-[var(--text-primary)]"
                                  }`}
                                >
                                  {score}%
                                </span>
                                {match.is_flagged ? (
                                  <span className="text-[9px] font-semibold text-red-600 uppercase tracking-widest whitespace-nowrap bg-red-50 px-1.5 rounded">
                                    FLAGGED
                                  </span>
                                ) : (
                                  <span className="text-[9px] font-semibold text-[var(--text-muted)] uppercase tracking-widest whitespace-nowrap">
                                    CLEAR
                                  </span>
                                )}
                              </div>
                            </td>

                            {/* Column 4: AI Reasoning */}
                            <td className="align-top pt-4">
                              {match.ai_reasoning ? (
                                <div className="reasoning-box bg-[var(--bg-secondary)] p-3 rounded text-sm text-[var(--text-secondary)] border border-[var(--border-subtle)]">
                                  <p className={isExpanded ? "" : "line-clamp-3"}>
                                    {match.ai_reasoning}
                                  </p>
                                </div>
                              ) : (
                                <span className="text-xs text-[var(--text-muted)] italic">
                                  {match.is_flagged
                                    ? "Reasoning pending..."
                                    : "Below threshold"}
                                </span>
                              )}
                            </td>
                          </tr>
                        );
                      })}
                    </React.Fragment>
                  );
                })}
            </tbody>
          </table>
        )}
      </div>
    </section>
  );
}
