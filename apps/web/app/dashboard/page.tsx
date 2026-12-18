"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  ArrowRight,
  CheckCircle2,
  Clock,
  Code2,
  Play,
  Terminal,
  Trophy,
} from "lucide-react";
import { SidebarNav } from "@/components/dashboard/sidebar-nav";
import { InterviewConfigModal } from "@/components/dashboard/interview-config-modal";
import { useAuth } from "@/hooks/use-auth";
import { api } from "@/lib/api-client";
import type {
  CandidateProfileResponse,
  InterviewResponse,
  QuestionSummary,
} from "@/types/api";

export default function DashboardPage() {
  const router = useRouter();
  const { user, loading: authLoading } = useAuth();
  const [profile, setProfile] = useState<CandidateProfileResponse | null>(null);
  const [questions, setQuestions] = useState<QuestionSummary[]>([]);
  const [interviews, setInterviews] = useState<InterviewResponse[]>([]);
  const [loading, setLoading] = useState(true);
  const [configOpen, setConfigOpen] = useState(false);

  useEffect(() => {
    if (!authLoading && !user) {
      router.replace("/login");
    }
  }, [authLoading, user, router]);

  useEffect(() => {
    if (!user) return;
    let cancelled = false;
    async function loadDashboard() {
      setLoading(true);
      try {
        const [prof, qs, ivs] = await Promise.all([
          api.candidates.getProfile(),
          api.questions.list(),
          api.interviews.list(),
        ]);
        if (!cancelled) {
          setProfile(prof);
          setQuestions(qs);
          setInterviews(ivs);
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    void loadDashboard();
    return () => {
      cancelled = true;
    };
  }, [user]);

  if (authLoading || !user) {
    return (
      <div className="min-h-screen bg-obsidian flex items-center justify-center text-sm text-slate-400">
        Loading MAITREYI workspace...
      </div>
    );
  }

  const stats = profile?.stats;

  return (
    <div className="min-h-screen bg-obsidian flex">
      <SidebarNav />

      <main className="flex-1 p-8 overflow-y-auto">
        <div className="max-w-6xl mx-auto space-y-8">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <div className="text-xs uppercase tracking-widest text-indigo-400 font-semibold">
                Candidate Command Center
              </div>
              <h1 className="mt-1 text-2xl font-bold text-white">
                Welcome, {user.full_name}
              </h1>
              <p className="mt-1 text-sm text-slate-400">
                Practice verified DSA challenges or launch a timed technical interview session.
              </p>
            </div>
            <button
              type="button"
              onClick={() => setConfigOpen(true)}
              className="px-5 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-sm font-semibold text-white transition flex items-center gap-2 shadow-lg shadow-indigo-600/20"
            >
              <Play className="h-4 w-4" />
              Start New Interview
            </button>
          </div>

          {/* Metrics Row */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <div className="rounded-2xl border border-borderSubtle bg-panel p-5">
              <div className="flex items-center justify-between text-slate-400 text-xs">
                <span>Problems Solved</span>
                <Trophy className="h-4 w-4 text-emerald-400" />
              </div>
              <div className="mt-2 text-2xl font-bold text-white">
                {loading ? "—" : stats?.solved_questions_count ?? 0}
              </div>
              <div className="mt-1 text-xs text-slate-500">
                Out of {questions.length} verified problems
              </div>
            </div>

            <div className="rounded-2xl border border-borderSubtle bg-panel p-5">
              <div className="flex items-center justify-between text-slate-400 text-xs">
                <span>Total Submissions</span>
                <Terminal className="h-4 w-4 text-indigo-400" />
              </div>
              <div className="mt-2 text-2xl font-bold text-white">
                {loading ? "—" : stats?.total_submissions ?? 0}
              </div>
              <div className="mt-1 text-xs text-slate-500">
                {stats?.accepted_submissions ?? 0} accepted full runs
              </div>
            </div>

            <div className="rounded-2xl border border-borderSubtle bg-panel p-5">
              <div className="flex items-center justify-between text-slate-400 text-xs">
                <span>Acceptance Rate</span>
                <CheckCircle2 className="h-4 w-4 text-cyan-400" />
              </div>
              <div className="mt-2 text-2xl font-bold text-white">
                {loading ? "—" : `${stats?.acceptance_rate ?? 0}%`}
              </div>
              <div className="mt-1 text-xs text-slate-500">
                Across public + hidden test suites
              </div>
            </div>

            <div className="rounded-2xl border border-borderSubtle bg-panel p-5">
              <div className="flex items-center justify-between text-slate-400 text-xs">
                <span>Interview Sessions</span>
                <Clock className="h-4 w-4 text-amber-400" />
              </div>
              <div className="mt-2 text-2xl font-bold text-white">
                {loading ? "—" : stats?.total_interviews ?? 0}
              </div>
              <div className="mt-1 text-xs text-slate-500">
                {stats?.completed_interviews ?? 0} completed sessions
              </div>
            </div>
          </div>

          {/* Verified DSA Question Library */}
          <section className="rounded-2xl border border-borderSubtle bg-panel overflow-hidden">
            <div className="px-6 py-4 border-b border-borderSubtle flex items-center justify-between">
              <div>
                <h2 className="text-base font-semibold text-white">
                  Verified DSA Problem Repository
                </h2>
                <p className="text-xs text-slate-400">
                  Open any challenge directly in the Monaco Coding Workspace to write, run, and submit solutions.
                </p>
              </div>
              <span className="text-xs px-2.5 py-1 rounded-full bg-indigo-500/10 border border-indigo-500/30 text-indigo-300">
                {questions.length} Verified
              </span>
            </div>

            <div className="divide-y divide-borderSubtle">
              {questions.map((q) => (
                <div
                  key={q.id}
                  className="px-6 py-4 flex flex-wrap items-center justify-between gap-4 hover:bg-surface/60 transition"
                >
                  <div>
                    <div className="flex items-center gap-2.5">
                      <span className="text-xs font-mono text-slate-400">
                        {q.code}
                      </span>
                      <span className="font-semibold text-white">{q.title}</span>
                      <span
                        className={`text-[11px] px-2 py-0.5 rounded-full font-medium ${
                          q.difficulty === "Easy"
                            ? "bg-emerald-500/15 text-emerald-300 border border-emerald-500/30"
                            : q.difficulty === "Medium"
                              ? "bg-amber-500/15 text-amber-300 border border-amber-500/30"
                              : "bg-rose-500/15 text-rose-300 border border-rose-500/30"
                        }`}
                      >
                        {q.difficulty}
                      </span>
                    </div>
                    <div className="mt-1.5 flex flex-wrap items-center gap-2 text-xs text-slate-400">
                      <span>{q.topic}</span>
                      <span>·</span>
                      <span>
                        Target: {q.expected_complexity.time} time /{" "}
                        {q.expected_complexity.space} space
                      </span>
                      {q.skills.map((skill) => (
                        <span
                          key={skill}
                          className="px-2 py-0.5 rounded-md bg-surface border border-borderSubtle text-[11px] text-slate-300"
                        >
                          {skill}
                        </span>
                      ))}
                    </div>
                  </div>

                  <Link
                    href={`/practice/${q.slug}`}
                    className="px-4 py-2 rounded-xl bg-surface hover:bg-indigo-600 border border-borderSubtle hover:border-indigo-500 text-xs font-semibold text-white transition flex items-center gap-1.5"
                  >
                    <Code2 className="h-3.5 w-3.5" />
                    Solve in Workspace
                    <ArrowRight className="h-3.5 w-3.5" />
                  </Link>
                </div>
              ))}

              {!loading && questions.length === 0 && (
                <div className="p-8 text-center text-sm text-slate-400">
                  No seeded questions found. Run{" "}
                  <code className="text-indigo-300">
                    python -m app.scripts.seed_questions
                  </code>{" "}
                  in <code>apps/api</code>.
                </div>
              )}
            </div>
          </section>

          {/* Recent Interview Sessions */}
          <section className="rounded-2xl border border-borderSubtle bg-panel overflow-hidden">
            <div className="px-6 py-4 border-b border-borderSubtle">
              <h2 className="text-base font-semibold text-white">
                Configured Interview Sessions
              </h2>
              <p className="text-xs text-slate-400">
                Resume active coding sessions or review completed snapshots.
              </p>
            </div>

            {interviews.length === 0 ? (
              <div className="p-8 text-center text-sm text-slate-400">
                No configured interview sessions yet. Click{" "}
                <button
                  type="button"
                  onClick={() => setConfigOpen(true)}
                  className="text-indigo-400 hover:underline font-medium"
                >
                  Start New Interview
                </button>{" "}
                to generate your first session snapshot.
              </div>
            ) : (
              <div className="divide-y divide-borderSubtle">
                {interviews.map((iv) => (
                  <div
                    key={iv.id}
                    className="px-6 py-4 flex flex-wrap items-center justify-between gap-4"
                  >
                    <div>
                      <div className="flex items-center gap-2.5">
                        <span className="font-semibold text-white">
                          {iv.config_snapshot.job_role} ·{" "}
                          {iv.config_snapshot.interview_type} Interview
                        </span>
                        <span className="text-[11px] px-2 py-0.5 rounded-full border border-cyan-500/30 bg-cyan-500/10 text-cyan-300">
                          {iv.status}
                        </span>
                      </div>
                      <div className="mt-1 text-xs text-slate-400">
                        {iv.config_snapshot.difficulty} ·{" "}
                        {iv.config_snapshot.programming_language.toUpperCase()} ·{" "}
                        {iv.duration_minutes} min · {iv.questions.length} question(s)
                      </div>
                    </div>
                    <Link
                      href={`/interview/${iv.id}`}
                      className="px-4 py-2 rounded-xl border border-borderSubtle bg-surface hover:border-indigo-500 text-xs font-semibold text-slate-200 transition"
                    >
                      Open Room
                    </Link>
                  </div>
                ))}
              </div>
            )}
          </section>
        </div>
      </main>

      <InterviewConfigModal
        open={configOpen}
        onClose={() => setConfigOpen(false)}
        defaultRole={user.target_role}
        defaultExperience={user.experience_level}
        defaultLanguage={user.primary_language}
      />
    </div>
  );
}
