"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  ArrowRight,
  Cpu,
  FileSearch,
  FlaskConical,
  FolderGit2,
  Loader2,
  Play,
  RotateCcw,
  Sparkles,
} from "lucide-react";
import { SidebarNav } from "@/components/dashboard/sidebar-nav";
import { useAuth } from "@/hooks/use-auth";
import { api } from "@/lib/api-client";
import type { LLMRuntimeStatus, ReportResponse } from "@/types/api";

export default function FounderShowcasePage() {
  const router = useRouter();
  const { user, loading: authLoading, setSession } = useAuth();
  const [llmStatus, setLlmStatus] = useState<LLMRuntimeStatus | null>(null);
  const [sessions, setSessions] = useState<Record<string, string>>({});
  const [repoId, setRepoId] = useState<string>("");
  const [candReports, setCandReports] = useState<{
    a?: ReportResponse;
    b?: ReportResponse;
    c?: ReportResponse;
  }>({});
  const [researchResult, setResearchResult] = useState<Record<string, unknown> | null>(
    null,
  );
  const [runningResearch, setRunningResearch] = useState(false);
  const [resetting, setResetting] = useState(false);

  useEffect(() => {
    if (!authLoading && !user) router.replace("/login");
  }, [authLoading, user, router]);

  async function hydrateShowcase(forceReset = false) {
    if (forceReset) setResetting(true);
    try {
      const boot = forceReset
        ? await api.demo.reset()
        : await api.demo.bootstrap();
      if (forceReset) {
        setSession({
          access_token: boot.access_token,
          token_type: boot.token_type,
          user: boot.user,
        });
      }
      setLlmStatus(boot.llm_runtime);
      setSessions(boot.showcase_sessions);
      setRepoId(boot.repo_workspace_session_id);

      const [repA, repB, repC] = await Promise.all([
        api.reports.get(boot.showcase_sessions.candidate_a_code_only_interview_id),
        api.reports.get(boot.showcase_sessions.candidate_b_ai_fluent_interview_id),
        api.reports.get(boot.showcase_sessions.candidate_c_debugger_interview_id),
      ]);
      setCandReports({ a: repA, b: repB, c: repC });
    } finally {
      setResetting(false);
    }
  }

  useEffect(() => {
    if (!user) return;
    void hydrateShowcase(false);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user?.id]);

  async function handleRunResearchStudy() {
    setRunningResearch(true);
    try {
      const res = await api.observability.runResearchValidation();
      setResearchResult(res);
    } finally {
      setRunningResearch(false);
    }
  }

  if (authLoading || !user) return null;

  const cards = [
    {
      label: "Candidate A · Memorized Code-Only",
      subtitle: "Optimal Two Sum code pasted, but claims O(1) space & cannot defend invariant",
      report: candReports.a,
      id: sessions.candidate_a_code_only_interview_id,
      accent: "border-amber-500/40",
    },
    {
      label: "Candidate B · AI-Fluent ML Architect",
      subtitle: "Steers PLAN + AGENT on Hybrid RAG RRF & defends every algorithmic trade-off",
      report: candReports.b,
      id: sessions.candidate_b_ai_fluent_interview_id,
      accent: "border-emerald-500/40",
    },
    {
      label: "Candidate C · Resilient Debugger",
      subtitle: "Hits hidden all-negative edge failure in v1, diagnoses invariant & fixes in v2",
      report: candReports.c,
      id: sessions.candidate_c_debugger_interview_id,
      accent: "border-cyan-500/40",
    },
  ];

  const irr = researchResult?.inter_rater_reliability as Record<string, number> | undefined;
  const agree = researchResult?.ai_to_human_agreement as Record<string, number> | undefined;
  const cls = researchResult?.classification_error_analysis as Record<string, number> | undefined;
  const inv = researchResult?.invariance_and_calibration as Record<string, number> | undefined;

  return (
    <div className="min-h-screen bg-obsidian flex">
      <SidebarNav />
      <main className="flex-1 p-8 overflow-y-auto">
        <div className="max-w-6xl mx-auto space-y-8">
          {/* Header + Live AI Runtime Banner */}
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div>
              <div className="inline-flex items-center gap-1.5 text-xs uppercase tracking-widest text-cyan-300 font-semibold">
                <Sparkles className="h-3.5 w-3.5" />
                Founder Interactive Demonstration Hub
              </div>
              <h1 className="mt-2 font-display text-3xl font-semibold tracking-tight text-ivory max-w-2xl leading-tight">
                Proving engineering understanding over surface correctness
              </h1>
              <p className="mt-2 text-sm text-ivory/50 max-w-2xl">
                Compare pre-seeded Candidate A, B, and C scorecards side-by-side, jump into a live Causal Self-Attention AI/ML interview, inspect the multi-file Git Repo IDE, or run the 3-rater human agreement study.
              </p>
            </div>

            <div className="flex items-center gap-2.5">
              {llmStatus && (
                <div
                  className={`px-3.5 py-2 rounded-xl border text-xs font-medium flex items-center gap-2 ${
                    llmStatus.is_live_neural_llm
                      ? "border-emerald-500/40 bg-emerald-500/10 text-emerald-200"
                      : "border-amber-500/40 bg-amber-500/10 text-amber-200"
                  }`}
                >
                  <Cpu className="h-4 w-4" />
                  {llmStatus.status_label}
                </div>
              )}
              <button
                type="button"
                disabled={resetting}
                onClick={() => void hydrateShowcase(true)}
                className="px-3.5 py-2 rounded-xl border border-borderSubtle bg-surface hover:bg-slate-800 text-xs font-medium text-slate-200 flex items-center gap-1.5"
              >
                <RotateCcw className={`h-3.5 w-3.5 ${resetting ? "animate-spin" : ""}`} />
                Reset Demo State
              </button>
            </div>
          </div>

          {/* 3 One-Click Live Interactive Entry Points */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            {sessions.live_aiml_interview_id && (
              <Link
                href={`/interview/${sessions.live_aiml_interview_id}`}
                className="rounded-2xl border border-indigo-500/40 bg-indigo-500/10 hover:bg-indigo-500/15 p-5 transition flex flex-col justify-between"
              >
                <div>
                  <div className="text-xs font-semibold text-indigo-300 uppercase">
                    Demo 1 · Adaptive AI/ML Interview
                  </div>
                  <div className="mt-1 text-base font-bold text-white">
                    AIML-002: Causal Self-Attention
                  </div>
                  <p className="mt-1 text-xs text-slate-300">
                    Enter an active Transformer interview room powered by your live LLM runtime.
                  </p>
                </div>
                <div className="mt-4 inline-flex items-center gap-1.5 text-xs font-semibold text-indigo-300">
                  <Play className="h-3.5 w-3.5" />
                  Enter Live Interview Room
                  <ArrowRight className="h-3.5 w-3.5" />
                </div>
              </Link>
            )}

            {repoId && (
              <Link
                href={`/repo-lab/${repoId}`}
                className="rounded-2xl border border-cyan-500/40 bg-cyan-500/10 hover:bg-cyan-500/15 p-5 transition flex flex-col justify-between"
              >
                <div>
                  <div className="text-xs font-semibold text-cyan-300 uppercase">
                    Demo 2 · Secure Agentic Repo Lab
                  </div>
                  <div className="mt-1 text-base font-bold text-white">
                    Multi-File Hybrid RAG Service
                  </div>
                  <p className="mt-1 text-xs text-slate-300">
                    Debug 3 regressions across files, run pytest, inspect git diff, and approve/rollback AI patches.
                  </p>
                </div>
                <div className="mt-4 inline-flex items-center gap-1.5 text-xs font-semibold text-cyan-300">
                  <FolderGit2 className="h-3.5 w-3.5" />
                  Open Repository IDE
                  <ArrowRight className="h-3.5 w-3.5" />
                </div>
              </Link>
            )}

            <Link
              href="/jd-builder"
              className="rounded-2xl border border-emerald-500/40 bg-emerald-500/10 hover:bg-emerald-500/15 p-5 transition flex flex-col justify-between"
            >
              <div>
                <div className="text-xs font-semibold text-emerald-300 uppercase">
                  Demo 4 · Ontology JD-to-Interview
                </div>
                <div className="mt-1 text-base font-bold text-white">
                  Job-Description-to-Interview
                </div>
                <p className="mt-1 text-xs text-slate-300">
                  Ingest any AI/ML or Systems JD to extract mandatory competencies, rubrics, and verified questions.
                </p>
              </div>
              <div className="mt-4 inline-flex items-center gap-1.5 text-xs font-semibold text-emerald-300">
                <FileSearch className="h-3.5 w-3.5" />
                Open JD Plan Builder
                <ArrowRight className="h-3.5 w-3.5" />
              </div>
            </Link>
          </div>

          {/* Candidate A vs Candidate B vs Candidate C Thesis Comparison */}
          <section className="space-y-4">
            <div>
              <h2 className="text-lg font-bold text-white">
                Demo 3 · Candidate A vs Candidate B vs Candidate C Differentiation
              </h2>
              <p className="text-xs text-slate-400">
                Separates working memorized code, AI-fluent architectural engineering, and multi-attempt root-cause debugging across Observed, Inferred, and Not Observed dimensions.
              </p>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
              {cards.map((c) => (
                <div
                  key={c.label}
                  className={`rounded-2xl border ${c.accent} bg-panel p-5 flex flex-col justify-between space-y-4`}
                >
                  <div className="space-y-3">
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <div className="text-sm font-bold text-white">{c.label}</div>
                        <p className="text-[11px] text-slate-400 mt-0.5">{c.subtitle}</p>
                      </div>
                      {c.report && (
                        <div className="text-right shrink-0">
                          <div className="text-2xl font-bold text-white font-mono">
                            {c.report.payload.summary.overall_score}
                          </div>
                          <div className="text-[10px] text-slate-400">overall</div>
                        </div>
                      )}
                    </div>

                    {c.report?.payload.summary.candidate_archetype && (
                      <div className="inline-block text-[10px] font-mono px-2 py-0.5 rounded bg-surface border border-borderSubtle text-cyan-300">
                        {c.report.payload.summary.candidate_archetype}
                      </div>
                    )}

                    {c.report?.payload.intelligence_dimensions && (
                      <div className="space-y-1.5 pt-1 text-[11px]">
                        {Object.entries(c.report.payload.intelligence_dimensions).map(
                          ([k, v]) => (
                            <div key={k} className="flex items-center justify-between">
                              <span className="text-slate-400 capitalize">
                                {k.replace("_intelligence", "").replace(/_/g, " ")}
                              </span>
                              <span className="font-mono font-semibold text-slate-100">
                                {v !== null ? `${v}/100` : "Not Observed"}
                              </span>
                            </div>
                          ),
                        )}
                      </div>
                    )}
                  </div>

                  {c.id && (
                    <div className="flex items-center gap-2 pt-2 border-t border-borderSubtle">
                      <Link
                        href={`/reports/${c.id}`}
                        className="flex-1 text-center py-1.5 rounded-lg bg-surface hover:bg-indigo-600 text-xs font-semibold text-white transition"
                      >
                        Full Scorecard
                      </Link>
                      <Link
                        href={`/interview/${c.id}/replay`}
                        className="px-3 py-1.5 rounded-lg border border-borderSubtle text-xs text-slate-300 hover:text-white"
                      >
                        Replay
                      </Link>
                    </div>
                  )}
                </div>
              ))}
            </div>
          </section>

          {/* Phase E & G Multi-Rater Human Expert Agreement & Fairness Validation */}
          <section className="rounded-2xl border border-borderSubtle bg-panel p-6 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-4">
              <div>
                <h2 className="text-base font-semibold text-white flex items-center gap-2">
                  <FlaskConical className="h-4 w-4 text-cyan-400" />
                  Demo 5 · Psychometric Validation Benchmark (12 Dev + 8 Held-Out Sessions × 3 Reference Ratings)
                </h2>
                <p className="text-xs text-slate-400">
                  Computes Shrout-Fleiss ICC(2,1) &amp; ICC(2,3), 1,000-bootstrap 95% CIs, 5-bin ECE, Brier score, Quadratic Weighted Kappa, and Name &amp; ESL phrasing invariance on curated benchmark fixtures.
                </p>
              </div>
              <button
                type="button"
                disabled={runningResearch}
                onClick={() => void handleRunResearchStudy()}
                className="px-4 py-2 rounded-xl bg-cyan-600 hover:bg-cyan-500 disabled:opacity-50 text-xs font-semibold text-slate-950 flex items-center gap-1.5"
              >
                {runningResearch ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                ) : (
                  <FlaskConical className="h-3.5 w-3.5" />
                )}
                Run Live Validation Study
              </button>
            </div>

            {researchResult && irr && agree && cls && inv && (
              <div className="space-y-3 pt-2 text-xs">
                <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-8 gap-3">
                  <div className="rounded-xl border border-borderSubtle bg-surface p-3">
                    <div className="text-slate-400">ICC(2,1) / ICC(2,3)</div>
                    <div className="mt-1 text-sm font-bold text-white font-mono">
                      {irr.icc_2_1_single_rater_absolute} / {irr.icc_2_k_panel_average_absolute}
                    </div>
                  </div>
                  <div className="rounded-xl border border-borderSubtle bg-surface p-3">
                    <div className="text-slate-400">Pearson r</div>
                    <div className="mt-1 text-lg font-bold text-emerald-300 font-mono">
                      {agree.pearson_r}
                    </div>
                  </div>
                  <div className="rounded-xl border border-borderSubtle bg-surface p-3">
                    <div className="text-slate-400">Spearman ρ</div>
                    <div className="mt-1 text-lg font-bold text-emerald-300 font-mono">
                      {agree.spearman_rho}
                    </div>
                  </div>
                  <div className="rounded-xl border border-borderSubtle bg-surface p-3">
                    <div className="text-slate-400">Weighted κ</div>
                    <div className="mt-1 text-lg font-bold text-cyan-300 font-mono">
                      {agree.quadratic_weighted_kappa}
                    </div>
                  </div>
                  <div className="rounded-xl border border-borderSubtle bg-surface p-3">
                    <div className="text-slate-400">Hire F1</div>
                    <div className="mt-1 text-lg font-bold text-cyan-300 font-mono">
                      {cls.f1_score}
                    </div>
                  </div>
                  <div className="rounded-xl border border-borderSubtle bg-surface p-3">
                    <div className="text-slate-400">5-Bin ECE / Brier</div>
                    <div className="mt-1 text-sm font-bold text-white font-mono">
                      {inv.binned_ece} / {inv.brier_score}
                    </div>
                  </div>
                  <div className="rounded-xl border border-borderSubtle bg-surface p-3">
                    <div className="text-slate-400">ESL Phrasing Δ</div>
                    <div className="mt-1 text-lg font-bold text-emerald-300 font-mono">
                      {inv.counterfactual_esl_phrasing_delta_points} pts
                    </div>
                  </div>
                  <div className="rounded-xl border border-borderSubtle bg-surface p-3">
                    <div className="text-slate-400">Name Twin Δ</div>
                    <div className="mt-1 text-lg font-bold text-emerald-300 font-mono">
                      {inv.counterfactual_demographic_delta_points} pts
                    </div>
                  </div>
                </div>
                {typeof researchResult.scientific_scope_disclosure === "string" && (
                  <div className="rounded-xl border border-slate-700 bg-obsidian/70 px-3.5 py-2.5 text-[11px] text-slate-400">
                    <strong className="text-slate-200">Methodology Scope &amp; Limitations:</strong>{" "}
                    {researchResult.scientific_scope_disclosure}
                  </div>
                )}
              </div>
            )}
          </section>
        </div>
      </main>
    </div>
  );
}
