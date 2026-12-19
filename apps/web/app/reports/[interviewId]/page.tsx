"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import {
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  Download,
  History,
  Share2,
  ShieldCheck,
} from "lucide-react";
import { SidebarNav } from "@/components/dashboard/sidebar-nav";
import { useAuth } from "@/hooks/use-auth";
import { api, ApiError } from "@/lib/api-client";
import type { ReportResponse } from "@/types/api";

export default function InterviewScorecardPage() {
  const params = useParams<{ interviewId: string }>();
  const router = useRouter();
  const { user, loading: authLoading } = useAuth();
  const [report, setReport] = useState<ReportResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [shareUrl, setShareUrl] = useState<string | null>(null);

  useEffect(() => {
    if (!authLoading && !user) router.replace("/login");
  }, [authLoading, user, router]);

  useEffect(() => {
    if (!user || !params?.interviewId) return;
    api.reports
      .get(params.interviewId)
      .then(setReport)
      .catch((err) =>
        setError(err instanceof ApiError ? err.message : "Failed to load report."),
      );
  }, [user, params?.interviewId]);

  async function handleDownloadPdf() {
    if (!params?.interviewId) return;
    const blob = await api.reports.downloadPdf(params.interviewId);
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `maitreyi-report-${params.interviewId.slice(0, 8)}.pdf`;
    a.click();
    URL.revokeObjectURL(url);
  }

  function handleDownloadJson() {
    if (!report) return;
    const blob = new Blob([JSON.stringify(report, null, 2)], {
      type: "application/json",
    });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `maitreyi-report-${report.interview_id.slice(0, 8)}.json`;
    a.click();
    URL.revokeObjectURL(url);
  }

  async function handleCreateShareLink() {
    if (!params?.interviewId) return;
    const created = await api.reports.share(params.interviewId, 72);
    const fullUrl = `${window.location.origin}/reports/shared/${created.share_token}`;
    setShareUrl(fullUrl);
  }

  if (authLoading || !user) return null;

  return (
    <div className="min-h-screen bg-obsidian flex">
      <SidebarNav />
      <main className="flex-1 p-8 overflow-y-auto">
        <div className="max-w-5xl mx-auto space-y-6">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <Link
              href="/reports"
              className="flex items-center gap-1.5 text-xs text-slate-400 hover:text-white"
            >
              <ArrowLeft className="h-4 w-4" />
              All Reports
            </Link>

            {report && (
              <div className="flex flex-wrap items-center gap-2">
                <Link
                  href={`/interview/${report.interview_id}/replay`}
                  className="px-3.5 py-2 rounded-xl border border-borderSubtle bg-surface hover:border-cyan-500 text-xs font-medium text-slate-200 flex items-center gap-1.5"
                >
                  <History className="h-3.5 w-3.5 text-cyan-400" />
                  Session Replay
                </Link>
                <button
                  type="button"
                  onClick={() => void handleCreateShareLink()}
                  className="px-3.5 py-2 rounded-xl border border-borderSubtle bg-surface hover:border-indigo-500 text-xs font-medium text-slate-200 flex items-center gap-1.5"
                >
                  <Share2 className="h-3.5 w-3.5 text-indigo-400" />
                  Consent Share Link
                </button>
                <button
                  type="button"
                  onClick={handleDownloadJson}
                  className="px-3.5 py-2 rounded-xl border border-borderSubtle bg-surface hover:bg-slate-800 text-xs font-medium text-slate-200 flex items-center gap-1.5"
                >
                  <Download className="h-3.5 w-3.5" />
                  JSON
                </button>
                <button
                  type="button"
                  onClick={() => void handleDownloadPdf()}
                  className="px-4 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-xs font-semibold text-white flex items-center gap-1.5"
                >
                  <Download className="h-3.5 w-3.5" />
                  Export PDF
                </button>
              </div>
            )}
          </div>

          {shareUrl && (
            <div className="rounded-xl border border-emerald-500/40 bg-emerald-500/10 p-3.5 text-xs text-emerald-200 flex items-center justify-between gap-4">
              <span>
                Expiring 72h share link (consent recorded):{" "}
                <a href={shareUrl} className="underline font-mono">
                  {shareUrl}
                </a>
              </span>
            </div>
          )}

          {error && (
            <div className="rounded-xl border border-rose-500/40 bg-rose-500/10 p-4 text-sm text-rose-200">
              {error}
            </div>
          )}

          {!report && !error && (
            <div className="p-12 text-center text-sm text-slate-400">
              Computing three-layer assessment scorecard...
            </div>
          )}

          {report && (
            <>
              {/* Hero Summary */}
              <section className="rounded-2xl border border-borderSubtle bg-panel p-6 space-y-4">
                <div className="flex flex-wrap items-start justify-between gap-6">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <div className="inline-flex items-center gap-1.5 text-xs text-emerald-300 bg-emerald-500/10 border border-emerald-500/30 px-2.5 py-0.5 rounded-full">
                        <ShieldCheck className="h-3.5 w-3.5" />
                        SHA-256 Verified Report ({report.integrity_sha256.slice(0, 10)})
                      </div>
                      {report.payload.summary.candidate_archetype && (
                        <span className="text-xs px-2.5 py-0.5 rounded-full border border-indigo-500/40 bg-indigo-500/15 text-indigo-300 font-mono font-semibold">
                          Archetype: {report.payload.summary.candidate_archetype}
                        </span>
                      )}
                      {report.payload.ai_attribution?.model_name && (
                        <span className="text-xs px-2.5 py-0.5 rounded-full border border-cyan-500/40 bg-cyan-500/10 text-cyan-200 font-mono">
                          Evaluator: {report.payload.ai_attribution.provider} · {report.payload.ai_attribution.model_name}
                        </span>
                      )}
                    </div>
                    <h1 className="mt-2 text-2xl font-bold text-white">
                      {report.payload.summary.job_role} ·{" "}
                      {report.payload.summary.interview_type} Assessment
                    </h1>
                    <p className="mt-1 text-xs text-slate-400 max-w-2xl">
                      {report.payload.methodology_disclosure}
                    </p>
                  </div>

                  <div className="text-right">
                    <div className="text-4xl font-bold text-white">
                      {report.payload.summary.overall_score}
                      <span className="text-lg text-slate-500">/100</span>
                    </div>
                    <div className="mt-1 text-xs text-cyan-300">
                      Confidence: {Math.round(report.payload.summary.confidence * 100)}%
                    </div>
                    {report.payload.summary.assisted_ratio > 0 && (
                      <div className="mt-1 text-[11px] text-amber-300">
                        AI Assistant Ratio:{" "}
                        {Math.round(report.payload.summary.assisted_ratio * 100)}%
                      </div>
                    )}
                  </div>
                </div>

                <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 pt-2">
                  <div className="rounded-xl bg-surface p-3.5 border border-borderSubtle">
                    <div className="text-[11px] text-slate-400">
                      Layer 1 · Deterministic
                    </div>
                    <div className="mt-1 text-xl font-bold text-white">
                      {report.payload.summary.deterministic_score}
                    </div>
                  </div>
                  <div className="rounded-xl bg-surface p-3.5 border border-borderSubtle">
                    <div className="text-[11px] text-slate-400">
                      Layer 2 · Technical Reasoning
                    </div>
                    <div className="mt-1 text-xl font-bold text-white">
                      {report.payload.summary.reasoning_score}
                    </div>
                  </div>
                  <div className="rounded-xl bg-surface p-3.5 border border-borderSubtle">
                    <div className="text-[11px] text-slate-400">
                      Layer 3 · Communication
                    </div>
                    <div className="mt-1 text-xl font-bold text-white">
                      {report.payload.summary.communication_score}
                    </div>
                  </div>
                  <div className="rounded-xl bg-surface p-3.5 border border-borderSubtle">
                    <div className="text-[11px] text-slate-400">Time Management</div>
                    <div className="mt-1 text-xl font-bold text-white">
                      {report.payload.summary.time_management_score}
                    </div>
                  </div>
                </div>
              </section>

              {/* Contradictory or Missing Evidence Alerts */}
              {(report.payload.contradictory_evidence.length > 0 ||
                report.payload.missing_evidence.length > 0) && (
                <section className="rounded-2xl border border-amber-500/40 bg-amber-500/10 p-5 space-y-2 text-xs">
                  <div className="flex items-center gap-2 font-semibold text-amber-300">
                    <AlertTriangle className="h-4 w-4" />
                    Evidence Completeness &amp; Consistency Flags
                  </div>
                  {report.payload.contradictory_evidence.map((c) => (
                    <div key={c} className="text-amber-100">
                      • <strong>Contradiction:</strong> {c}
                    </div>
                  ))}
                  {report.payload.missing_evidence.map((m) => (
                    <div key={m} className="text-amber-200/80">
                      • <strong>Missing Evidence:</strong> {m}
                    </div>
                  ))}
                </section>
              )}

              {/* 6 MAITREYI Intelligence Dimensions */}
              {report.payload.intelligence_dimensions &&
                Object.keys(report.payload.intelligence_dimensions).length > 0 && (
                  <section className="rounded-2xl border border-indigo-500/30 bg-panel p-6 space-y-4">
                    <div>
                      <h2 className="text-base font-semibold text-white">
                        6 MAITREYI Engineering Intelligence Dimensions
                      </h2>
                      <p className="text-xs text-slate-400">
                        Separates raw code execution from reasoning, debugging recovery, AI fluency, and architectural defense.
                      </p>
                    </div>
                    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3.5">
                      {Object.entries(report.payload.intelligence_dimensions).map(
                        ([dimKey, val]) => {
                          const evMeta = report.payload.intelligence_evidence?.[dimKey];
                          const statusLabel = evMeta?.status || (val === null ? "NOT_OBSERVED" : "OBSERVED");
                          const badgeCls =
                            statusLabel === "OBSERVED"
                              ? "border-emerald-500/40 bg-emerald-500/10 text-emerald-300"
                              : statusLabel === "INFERRED"
                                ? "border-amber-500/40 bg-amber-500/10 text-amber-300"
                                : "border-slate-600 bg-slate-800/80 text-slate-400";
                          return (
                            <div
                              key={dimKey}
                              className="rounded-xl border border-borderSubtle bg-surface/80 p-3.5 space-y-2"
                            >
                              <div className="flex items-center justify-between gap-2">
                                <div className="text-xs text-slate-200 capitalize font-semibold">
                                  {dimKey.replace(/_/g, " ")}
                                </div>
                                <span className={`text-[10px] font-mono px-2 py-0.5 rounded border ${badgeCls}`}>
                                  {statusLabel.replace("_", " ")}
                                </span>
                              </div>

                              {val !== null ? (
                                <>
                                  <div className="flex items-baseline justify-between">
                                    <div className="text-xl font-bold text-cyan-300 font-mono">
                                      {val}
                                      <span className="text-xs text-slate-500">/100</span>
                                    </div>
                                    {evMeta?.uncertainty_band != null && (
                                      <span className="text-[10px] font-mono text-slate-400">
                                        ±{evMeta.uncertainty_band} pts
                                      </span>
                                    )}
                                  </div>
                                  <div className="h-1.5 rounded-full bg-obsidian overflow-hidden">
                                    <div
                                      className="h-full bg-gradient-to-r from-cyan-400 to-emerald-400"
                                      style={{ width: `${Math.min(100, Math.max(0, val))}%` }}
                                    />
                                  </div>
                                </>
                              ) : (
                                <div className="py-1 text-xs font-mono text-slate-400">
                                  Not Observed in Session
                                </div>
                              )}

                              {evMeta?.what_was_observed?.[0] && (
                                <p className="text-[11px] text-slate-400 leading-snug">
                                  {evMeta.what_was_observed[0]}
                                </p>
                              )}
                            </div>
                          );
                        },
                      )}
                    </div>
                  </section>
                )}

              {/* Privacy-Conscious Integrity & Work-Pattern Context */}
              {report.payload.integrity_summary && (
                <section className="rounded-2xl border border-borderSubtle bg-panel p-6 space-y-3 text-xs">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h2 className="text-base font-semibold text-white">
                      Work-Pattern, Provenance &amp; Session Integrity Context
                    </h2>
                    <span className="text-[11px] text-slate-400 font-mono">
                      Independent runs:{" "}
                      {report.payload.integrity_summary.provenance_breakdown.independent_submissions}{" "}
                      · AI-assisted runs:{" "}
                      {report.payload.integrity_summary.provenance_breakdown.ai_assisted_submissions}
                    </span>
                  </div>
                  <p className="text-slate-400">
                    {report.payload.integrity_summary.policy_disclosure}
                  </p>
                  {report.payload.integrity_summary.reviewer_context_notes.map((note) => (
                    <div
                      key={note}
                      className="rounded-lg border border-borderSubtle bg-surface/70 px-3 py-2 text-slate-200"
                    >
                      • {note}
                    </div>
                  ))}
                </section>
              )}

              {/* 6-Dimension Rubric Breakdown */}
              <section className="rounded-2xl border border-borderSubtle bg-panel p-6 space-y-4">
                <h2 className="text-base font-semibold text-white">
                  Rubric Dimension Breakdown
                </h2>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  {Object.entries(report.payload.dimension_scores).map(
                    ([dim, score]) => (
                      <div key={dim} className="space-y-1.5">
                        <div className="flex justify-between text-xs">
                          <span className="text-slate-300 capitalize">
                            {dim.replace(/_/g, " ")} (weight{" "}
                            {Math.round(
                              (report.payload.rubric_weights[dim] || 0) * 100,
                            )}
                            %)
                          </span>
                          <span className="font-mono font-semibold text-white">
                            {score}/100
                          </span>
                        </div>
                        <div className="h-2 rounded-full bg-surface overflow-hidden">
                          <div
                            className="h-full bg-gradient-to-r from-indigo-500 to-cyan-400"
                            style={{ width: `${Math.min(100, Math.max(0, score))}%` }}
                          />
                        </div>
                      </div>
                    ),
                  )}
                </div>
              </section>

              {/* Question-wise Breakdown */}
              <section className="rounded-2xl border border-borderSubtle bg-panel p-6 space-y-4">
                <h2 className="text-base font-semibold text-white">
                  Question-Level Execution Breakdown
                </h2>
                <div className="divide-y divide-borderSubtle">
                  {report.payload.question_breakdown.map((q) => (
                    <div
                      key={q.question_id}
                      className="py-3 flex flex-wrap items-center justify-between gap-4 text-xs"
                    >
                      <div>
                        <span className="font-mono text-indigo-400">{q.code}</span>{" "}
                        <span className="font-semibold text-white">{q.title}</span>{" "}
                        <span className="text-slate-400">
                          ({q.topic} · {q.difficulty})
                        </span>
                      </div>
                      <div className="flex items-center gap-3 font-mono">
                        <span
                          className={
                            q.verdict === "ACCEPTED"
                              ? "text-emerald-300"
                              : "text-rose-300"
                          }
                        >
                          {q.verdict}
                        </span>
                        <span className="text-slate-400">
                          {q.passed_count}/{q.total_count} tests
                        </span>
                        <span className="text-white font-semibold">
                          {q.question_score}/100
                        </span>
                      </div>
                    </div>
                  ))}
                </div>
              </section>

              {/* Strengths, Weaknesses & Recommendations */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <section className="rounded-2xl border border-borderSubtle bg-panel p-5 space-y-2.5 text-xs">
                  <h3 className="font-semibold text-emerald-300 flex items-center gap-1.5">
                    <CheckCircle2 className="h-4 w-4" />
                    Demonstrated Strengths
                  </h3>
                  {report.payload.strengths.length === 0 ? (
                    <p className="text-slate-400">
                      Complete full submissions and follow-up discussions to surface strengths.
                    </p>
                  ) : (
                    report.payload.strengths.map((s) => (
                      <p key={s} className="text-slate-300">
                        • {s}
                      </p>
                    ))
                  )}
                </section>

                <section className="rounded-2xl border border-borderSubtle bg-panel p-5 space-y-2.5 text-xs">
                  <h3 className="font-semibold text-indigo-300">
                    Actionable Recommendations
                  </h3>
                  {report.payload.recommendations.map((r) => (
                    <p key={r} className="text-slate-300">
                      • {r}
                    </p>
                  ))}
                </section>
              </div>

              {/* Supporting Evidence Traceability Table */}
              <section className="rounded-2xl border border-borderSubtle bg-panel p-6 space-y-3">
                <h2 className="text-base font-semibold text-white">
                  Traceable Assessment Evidence ({report.payload.evidence_references.length})
                </h2>
                <div className="space-y-2.5 text-xs">
                  {report.payload.evidence_references.map((ev) => (
                    <div
                      key={ev.id}
                      className="rounded-xl border border-borderSubtle bg-surface/70 p-3.5 space-y-1"
                    >
                      <div className="flex items-center justify-between">
                        <span className="font-semibold text-cyan-300 capitalize">
                          {ev.dimension.replace(/_/g, " ")}
                        </span>
                        <span className="font-mono text-[10px] text-slate-400">
                          {ev.evidence_type} · ref:{ev.evidence_ref_id.slice(0, 8)}
                        </span>
                      </div>
                      {ev.quote && (
                        <div className="font-mono text-[11px] text-slate-300 bg-obsidian/70 rounded p-2">
                          {ev.quote}
                        </div>
                      )}
                      <div className="text-slate-400">{ev.rationale}</div>
                    </div>
                  ))}
                </div>
              </section>
            </>
          )}
        </div>
      </main>
    </div>
  );
}
