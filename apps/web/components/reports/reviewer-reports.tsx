"use client";

import React, { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import {
  Building2,
  Check,
  FileText,
  History,
  Link2,
  Search,
  Users,
} from "lucide-react";
import { SidebarNav } from "@/components/dashboard/sidebar-nav";
import { api } from "@/lib/api-client";

interface CandidateRow {
  invitation_id: string;
  candidate_name: string;
  candidate_email: string;
  interview_id: string | null;
  status: string;
  overall_score: number | null;
  confidence: number | null;
  candidate_archetype: string | null;
  intelligence_dimensions: Record<string, number | null>;
}

interface AssessmentGroup {
  orgName: string;
  assessmentId: string;
  title: string;
  jobRole: string;
  difficulty: string;
  candidates: CandidateRow[];
}

function statusClasses(status: string): string {
  const s = status.toUpperCase();
  if (s === "COMPLETED")
    return "border-emerald-500/30 bg-emerald-500/10 text-emerald-300";
  if (s === "IN_PROGRESS" || s === "ACTIVE")
    return "border-cyan-500/30 bg-cyan-500/10 text-cyan-300";
  if (s === "PENDING" || s === "INVITED")
    return "border-amber-500/30 bg-amber-500/10 text-amber-300";
  return "border-borderSubtle bg-surface text-ivory/50";
}

function scoreTone(score: number | null): string {
  if (score === null) return "text-ivory/30";
  if (score >= 75) return "text-emerald-300";
  if (score >= 55) return "text-amber-300";
  return "text-rose-300";
}

export function ReviewerReports() {
  const [groups, setGroups] = useState<AssessmentGroup[]>([]);
  const [loading, setLoading] = useState(true);
  const [query, setQuery] = useState("");
  const [copied, setCopied] = useState<string | null>(null);
  const [sharing, setSharing] = useState<string | null>(null);
  const [shareError, setShareError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    async function load() {
      setLoading(true);
      try {
        const orgs = await api.recruiters.listOrganizations();
        const perOrg = await Promise.all(
          orgs.map(async (org) => {
            const assessments = await api.recruiters
              .listAssessments(org.id)
              .catch(() => []);
            const comparisons = await Promise.all(
              assessments.map((a) =>
                api.recruiters
                  .compareCandidates(a.id)
                  .then((cmp) => ({ a, cmp }))
                  .catch(() => null),
              ),
            );
            return comparisons
              .filter((c): c is NonNullable<typeof c> => c !== null)
              .map(({ a, cmp }) => ({
                orgName: org.name,
                assessmentId: a.id,
                title: cmp.title || a.title,
                jobRole: a.job_role,
                difficulty: a.difficulty,
                candidates: cmp.candidates as CandidateRow[],
              }));
          }),
        );
        if (!cancelled) setGroups(perOrg.flat());
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    void load();
    return () => {
      cancelled = true;
    };
  }, []);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return groups;
    return groups
      .map((g) => ({
        ...g,
        candidates: g.candidates.filter(
          (c) =>
            c.candidate_name.toLowerCase().includes(q) ||
            c.candidate_email.toLowerCase().includes(q) ||
            (c.candidate_archetype ?? "").toLowerCase().includes(q),
        ),
      }))
      .filter(
        (g) => g.candidates.length > 0 || g.title.toLowerCase().includes(q),
      );
  }, [groups, query]);

  const totalCandidates = groups.reduce((n, g) => n + g.candidates.length, 0);

  async function handleCopyShareLink(interviewId: string) {
    setShareError(null);
    setSharing(interviewId);
    try {
      const res = await api.reports.share(interviewId);
      const url = `${window.location.origin}/reports/shared/${res.share_token}`;
      await navigator.clipboard.writeText(url);
      setCopied(interviewId);
      window.setTimeout(() => setCopied(null), 2200);
    } catch {
      setShareError(
        "Could not create a share link for this candidate. Try again.",
      );
    } finally {
      setSharing(null);
    }
  }

  return (
    <div className="min-h-screen bg-obsidian flex">
      <SidebarNav />
      <main className="flex-1 p-8 overflow-y-auto">
        <div className="max-w-5xl mx-auto space-y-6">
          <div className="flex flex-wrap items-end justify-between gap-4 animate-fade-up">
            <div>
              <div className="text-[11px] uppercase tracking-[0.2em] text-indigo-300/80 font-medium">
                Interviewer console
              </div>
              <div className="mt-2 h-px w-10 rule-gold" />
              <h1 className="mt-3 font-display text-3xl font-semibold tracking-tight text-ivory">
                Candidate scorecards
              </h1>
              <p className="mt-2 text-sm text-ivory/50 max-w-2xl">
                Every invited candidate across your assessments, ranked by
                overall score. Open a full scorecard, replay the session, or copy
                a consent-gated share link.
              </p>
            </div>
            <div className="relative">
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-ivory/30" />
              <input
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Search name, email, archetype…"
                className="w-64 rounded-xl border border-borderSubtle bg-obsidian/60 pl-9 pr-3 py-2.5 text-sm text-ivory placeholder-ivory/25 transition-colors focus:border-indigo-500/60 focus:outline-none"
              />
            </div>
          </div>

          {shareError && (
            <div
              role="alert"
              className="rounded-xl border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-xs text-rose-200"
            >
              {shareError}
            </div>
          )}

          {loading ? (
            <div className="space-y-3">
              {[0, 1, 2].map((i) => (
                <div
                  key={i}
                  className="h-24 rounded-2xl border border-borderSubtle bg-panel/60 animate-pulse"
                />
              ))}
            </div>
          ) : totalCandidates === 0 ? (
            <div className="rounded-2xl border border-borderSubtle bg-panel p-10 text-center">
              <div className="mx-auto h-12 w-12 rounded-2xl border border-indigo-500/25 bg-indigo-500/10 flex items-center justify-center">
                <Users className="h-5 w-5 text-indigo-300" />
              </div>
              <h2 className="mt-4 font-display text-xl font-semibold text-ivory">
                No candidate scorecards yet
              </h2>
              <p className="mx-auto mt-2 max-w-md text-sm text-ivory/50">
                Create an organization and an assessment, then invite candidates.
                Their scorecards appear here the moment they finish an interview.
              </p>
              <Link
                href="/recruiter"
                className="mt-5 inline-flex items-center gap-2 rounded-xl bg-gold-sheen px-5 py-2.5 text-sm font-semibold text-ink transition-all duration-300 hover:shadow-gold active:scale-[0.98]"
              >
                <Building2 className="h-4 w-4" />
                Go to the recruiter platform
              </Link>
            </div>
          ) : (
            <div className="space-y-5">
              {filtered.map((g) => (
                <section
                  key={g.assessmentId}
                  className="rounded-2xl border border-borderSubtle bg-panel overflow-hidden animate-fade-up"
                >
                  <div className="flex flex-wrap items-center justify-between gap-3 border-b border-borderSubtle px-6 py-4">
                    <div>
                      <h2 className="font-display text-lg font-medium text-ivory">
                        {g.title}
                      </h2>
                      <div className="mt-0.5 text-xs text-ivory/45">
                        {g.orgName} · {g.jobRole} · {g.difficulty}
                      </div>
                    </div>
                    <span className="rounded-full border border-indigo-500/25 bg-indigo-500/10 px-2.5 py-1 text-[11px] text-indigo-200">
                      {g.candidates.length} candidate
                      {g.candidates.length === 1 ? "" : "s"}
                    </span>
                  </div>

                  {g.candidates.length === 0 ? (
                    <div className="px-6 py-8 text-center text-sm text-ivory/40">
                      No candidates match your search in this assessment.
                    </div>
                  ) : (
                    <div className="divide-y divide-borderSubtle">
                      {g.candidates.map((c, idx) => {
                        const completed =
                          c.status.toUpperCase() === "COMPLETED" &&
                          !!c.interview_id;
                        return (
                          <div
                            key={c.invitation_id}
                            className="flex flex-wrap items-center gap-4 px-6 py-4 hover:bg-surface/40 transition-colors"
                          >
                            <div className="w-6 shrink-0 text-center font-mono text-xs tabular-nums text-ivory/30">
                              {idx + 1}
                            </div>

                            <div className="min-w-[180px] flex-1">
                              <div className="flex items-center gap-2">
                                <span className="font-medium text-ivory truncate">
                                  {c.candidate_name}
                                </span>
                                <span
                                  className={`shrink-0 rounded-full border px-2 py-0.5 text-[10px] font-medium ${statusClasses(c.status)}`}
                                >
                                  {c.status}
                                </span>
                              </div>
                              <div className="mt-0.5 text-xs text-ivory/40 truncate">
                                {c.candidate_email}
                                {c.candidate_archetype
                                  ? ` · ${c.candidate_archetype}`
                                  : ""}
                              </div>
                            </div>

                            <div className="flex items-center gap-6">
                              <div className="text-right">
                                <div
                                  className={`font-display text-2xl font-semibold tabular-nums leading-none ${scoreTone(c.overall_score)}`}
                                >
                                  {c.overall_score ?? "—"}
                                </div>
                                <div className="mt-1 text-[10px] uppercase tracking-wide text-ivory/35">
                                  overall
                                </div>
                              </div>
                              <div className="hidden sm:block text-right">
                                <div className="font-mono text-sm tabular-nums text-ivory/80">
                                  {c.confidence !== null
                                    ? `${Math.round(c.confidence * 100)}%`
                                    : "—"}
                                </div>
                                <div className="mt-1 text-[10px] uppercase tracking-wide text-ivory/35">
                                  confidence
                                </div>
                              </div>
                            </div>

                            <div className="flex items-center gap-2">
                              {completed && (
                                <Link
                                  href={`/reports/${c.interview_id}`}
                                  className="inline-flex items-center gap-1.5 rounded-xl bg-gold-sheen px-3.5 py-2 text-xs font-semibold text-ink transition-all duration-300 hover:shadow-gold-sm active:scale-[0.98]"
                                >
                                  <FileText className="h-3.5 w-3.5" />
                                  Scorecard
                                </Link>
                              )}
                              {c.interview_id && (
                                <>
                                  <Link
                                    href={`/interview/${c.interview_id}/replay`}
                                    title="Replay session"
                                    className="inline-flex items-center gap-1.5 rounded-xl border border-borderSubtle bg-surface px-3 py-2 text-xs font-medium text-ivory/70 transition-colors hover:border-indigo-500/40 hover:text-ivory"
                                  >
                                    <History className="h-3.5 w-3.5" />
                                    Replay
                                  </Link>
                                  <button
                                    type="button"
                                    onClick={() =>
                                      void handleCopyShareLink(c.interview_id!)
                                    }
                                    disabled={sharing === c.interview_id}
                                    title="Copy a consent-gated share link"
                                    className="inline-flex items-center gap-1.5 rounded-xl border border-borderSubtle bg-surface px-3 py-2 text-xs font-medium text-ivory/70 transition-colors hover:border-indigo-500/40 hover:text-ivory disabled:opacity-50"
                                  >
                                    {copied === c.interview_id ? (
                                      <>
                                        <Check className="h-3.5 w-3.5 text-emerald-400" />
                                        Copied
                                      </>
                                    ) : (
                                      <>
                                        <Link2 className="h-3.5 w-3.5" />
                                        Share
                                      </>
                                    )}
                                  </button>
                                </>
                              )}
                            </div>
                          </div>
                        );
                      })}
                    </div>
                  )}
                </section>
              ))}
            </div>
          )}
        </div>
      </main>
    </div>
  );
}
