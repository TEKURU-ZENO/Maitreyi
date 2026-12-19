"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { FileText, History, Play } from "lucide-react";
import { SidebarNav } from "@/components/dashboard/sidebar-nav";
import { ReviewerReports } from "@/components/reports/reviewer-reports";
import { useRoleGuard } from "@/hooks/use-role-guard";
import { ALL_ROLES, isRecruiterSide } from "@/lib/roles";
import { api } from "@/lib/api-client";
import type { InterviewResponse } from "@/types/api";

export default function ReportsListPage() {
  const { user, loading, authorized } = useRoleGuard(ALL_ROLES);
  const [interviews, setInterviews] = useState<InterviewResponse[]>([]);

  const reviewer = isRecruiterSide(user?.role);

  useEffect(() => {
    if (!user || reviewer) return;
    api.interviews.list().then(setInterviews).catch(() => {});
  }, [user, reviewer]);

  if (loading || !authorized || !user) return null;

  // Interviewers get the cross-candidate scorecard console.
  if (reviewer) return <ReviewerReports />;

  // Candidates see their own session scorecards & replays.
  return (
    <div className="min-h-screen bg-obsidian flex">
      <SidebarNav />
      <main className="flex-1 p-8 overflow-y-auto">
        <div className="max-w-5xl mx-auto space-y-6">
          <div className="animate-fade-up">
            <div className="text-[11px] uppercase tracking-[0.2em] text-indigo-300/80 font-medium">
              Your assessments
            </div>
            <div className="mt-2 h-px w-10 rule-gold" />
            <h1 className="mt-3 font-display text-3xl font-semibold tracking-tight text-ivory">
              Scorecards &amp; session replays
            </h1>
            <p className="mt-2 text-sm text-ivory/50 max-w-2xl">
              Inspect your three-layer rubric evaluations, export PDF or JSON
              scorecards, or reconstruct a session event by event.
            </p>
          </div>

          <div className="rounded-2xl border border-borderSubtle bg-panel divide-y divide-borderSubtle">
            {interviews.length === 0 ? (
              <div className="p-10 text-center text-sm text-ivory/50">
                No interview sessions yet. Launch a technical interview from the{" "}
                <Link href="/dashboard" className="text-indigo-300 hover:text-indigo-200 font-medium">
                  dashboard
                </Link>{" "}
                to generate your first evidence-backed scorecard.
              </div>
            ) : (
              interviews.map((iv) => (
                <div
                  key={iv.id}
                  className="p-5 flex flex-wrap items-center justify-between gap-4 hover:bg-surface/40 transition-colors"
                >
                  <div>
                    <div className="flex items-center gap-2.5">
                      <span className="font-medium text-ivory">
                        {iv.config_snapshot.job_role} ·{" "}
                        {iv.config_snapshot.interview_type}
                      </span>
                      <span className="text-[11px] px-2 py-0.5 rounded-full border border-cyan-500/30 bg-cyan-500/10 text-cyan-300">
                        {iv.status}
                      </span>
                    </div>
                    <div className="mt-1 text-xs text-ivory/40">
                      {iv.config_snapshot.difficulty} ·{" "}
                      {iv.config_snapshot.programming_language.toUpperCase()} ·{" "}
                      {iv.questions.length} question(s) ·{" "}
                      {new Date(iv.created_at).toLocaleString()}
                    </div>
                  </div>

                  <div className="flex items-center gap-2.5">
                    {iv.status !== "COMPLETED" && (
                      <Link
                        href={`/interview/${iv.id}`}
                        className="px-3.5 py-2 rounded-xl border border-borderSubtle bg-surface hover:border-cyan-500/40 text-xs font-medium text-ivory/80 flex items-center gap-1.5 transition-colors"
                      >
                        <Play className="h-3.5 w-3.5 text-cyan-400" />
                        Resume room
                      </Link>
                    )}
                    <Link
                      href={`/interview/${iv.id}/replay`}
                      className="px-3.5 py-2 rounded-xl border border-borderSubtle bg-surface hover:border-indigo-500/40 text-xs font-medium text-ivory/80 flex items-center gap-1.5 transition-colors"
                    >
                      <History className="h-3.5 w-3.5 text-indigo-400" />
                      Replay
                    </Link>
                    <Link
                      href={`/reports/${iv.id}`}
                      className="px-4 py-2 rounded-xl bg-gold-sheen text-ink text-xs font-semibold flex items-center gap-1.5 transition-all duration-300 hover:shadow-gold-sm active:scale-[0.98]"
                    >
                      <FileText className="h-3.5 w-3.5" />
                      View scorecard
                    </Link>
                  </div>
                </div>
              ))
            )}
          </div>
        </div>
      </main>
    </div>
  );
}
