"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { FileText, History, Play } from "lucide-react";
import { SidebarNav } from "@/components/dashboard/sidebar-nav";
import { useAuth } from "@/hooks/use-auth";
import { api } from "@/lib/api-client";
import type { InterviewResponse } from "@/types/api";

export default function ReportsListPage() {
  const router = useRouter();
  const { user, loading } = useAuth();
  const [interviews, setInterviews] = useState<InterviewResponse[]>([]);

  useEffect(() => {
    if (!loading && !user) router.replace("/login");
  }, [loading, user, router]);

  useEffect(() => {
    if (!user) return;
    api.interviews.list().then(setInterviews).catch(() => {});
  }, [user]);

  if (loading || !user) return null;

  return (
    <div className="min-h-screen bg-obsidian flex">
      <SidebarNav />
      <main className="flex-1 p-8 overflow-y-auto">
        <div className="max-w-5xl mx-auto space-y-6">
          <div>
            <div className="text-xs uppercase tracking-widest text-indigo-400 font-semibold">
              Phase 06–08 · Assessment &amp; Replay
            </div>
            <h1 className="mt-1 text-2xl font-bold text-white">
              Evidence-Backed Scorecards &amp; Session Replays
            </h1>
            <p className="mt-1 text-sm text-slate-400">
              Inspect three-layer rubric evaluations, export PDF/JSON scorecards, or reconstruct sessions event-by-event.
            </p>
          </div>

          <div className="rounded-2xl border border-borderSubtle bg-panel divide-y divide-borderSubtle">
            {interviews.length === 0 ? (
              <div className="p-10 text-center text-sm text-slate-400">
                No interview sessions yet. Launch a technical interview from the{" "}
                <Link href="/dashboard" className="text-indigo-400 hover:underline">
                  Dashboard
                </Link>{" "}
                to generate your first evidence-backed scorecard.
              </div>
            ) : (
              interviews.map((iv) => (
                <div
                  key={iv.id}
                  className="p-5 flex flex-wrap items-center justify-between gap-4 hover:bg-surface/50 transition"
                >
                  <div>
                    <div className="flex items-center gap-2.5">
                      <span className="font-semibold text-white">
                        {iv.config_snapshot.job_role} ·{" "}
                        {iv.config_snapshot.interview_type}
                      </span>
                      <span className="text-[11px] px-2 py-0.5 rounded-full border border-cyan-500/30 bg-cyan-500/10 text-cyan-300">
                        {iv.status}
                      </span>
                    </div>
                    <div className="mt-1 text-xs text-slate-400">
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
                        className="px-3.5 py-2 rounded-xl border border-borderSubtle bg-surface hover:border-cyan-500 text-xs font-medium text-slate-200 flex items-center gap-1.5"
                      >
                        <Play className="h-3.5 w-3.5 text-cyan-400" />
                        Resume Room
                      </Link>
                    )}
                    <Link
                      href={`/interview/${iv.id}/replay`}
                      className="px-3.5 py-2 rounded-xl border border-borderSubtle bg-surface hover:border-indigo-500 text-xs font-medium text-slate-200 flex items-center gap-1.5"
                    >
                      <History className="h-3.5 w-3.5 text-indigo-400" />
                      Replay
                    </Link>
                    <Link
                      href={`/reports/${iv.id}`}
                      className="px-4 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-xs font-semibold text-white flex items-center gap-1.5"
                    >
                      <FileText className="h-3.5 w-3.5" />
                      View Scorecard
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
