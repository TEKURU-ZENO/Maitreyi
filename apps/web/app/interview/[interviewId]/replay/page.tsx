"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { ArrowLeft, CheckCircle2, FileText, ShieldCheck } from "lucide-react";
import { SidebarNav } from "@/components/dashboard/sidebar-nav";
import { useAuth } from "@/hooks/use-auth";
import { api, ApiError } from "@/lib/api-client";

interface TimelineStep {
  kind: "event" | "transcript";
  id: string;
  sequence: number;
  timestamp: string;
  title: string;
  actor?: string;
  speaker?: string;
  content?: string;
  submission_id?: string | null;
  payload?: Record<string, unknown>;
}

interface ReplaySubmission {
  id: string;
  version_number: number;
  mode: string;
  language: string;
  status: string;
  code_sha256: string;
  source_code: string;
}

export default function InterviewReplayPage() {
  const params = useParams<{ interviewId: string }>();
  const router = useRouter();
  const { user, loading: authLoading } = useAuth();
  const [replay, setReplay] = useState<{
    integrity?: { replay_verified?: boolean };
    timeline?: TimelineStep[];
    submissions?: ReplaySubmission[];
  } | null>(null);
  const [selectedIdx, setSelectedIdx] = useState(0);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!authLoading && !user) router.replace("/login");
  }, [authLoading, user, router]);

  useEffect(() => {
    if (!user || !params?.interviewId) return;
    api.interviews
      .replay(params.interviewId)
      .then((data) => {
        setReplay(data as typeof replay);
        setSelectedIdx(0);
      })
      .catch((err) =>
        setError(err instanceof ApiError ? err.message : "Failed to reconstruct replay."),
      );
  }, [user, params?.interviewId]);

  if (authLoading || !user) return null;

  const timeline = replay?.timeline || [];
  const activeStep = timeline[selectedIdx] || null;
  const submissions = replay?.submissions || [];

  return (
    <div className="min-h-screen bg-obsidian flex">
      <SidebarNav />
      <main className="flex-1 p-8 overflow-y-auto">
        <div className="max-w-6xl mx-auto space-y-6">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <Link
              href="/reports"
              className="flex items-center gap-1.5 text-xs text-slate-400 hover:text-white"
            >
              <ArrowLeft className="h-4 w-4" />
              Back to Scorecards
            </Link>
            {params?.interviewId && (
              <Link
                href={`/reports/${params.interviewId}`}
                className="px-4 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-xs font-semibold text-white flex items-center gap-1.5"
              >
                <FileText className="h-3.5 w-3.5" />
                Open Scorecard
              </Link>
            )}
          </div>

          {error && (
            <div className="rounded-xl border border-rose-500/40 bg-rose-500/10 p-4 text-sm text-rose-200">
              {error}
            </div>
          )}

          {replay && (
            <>
              <div className="rounded-2xl border border-borderSubtle bg-panel p-6 space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-4">
                  <div>
                    <h1 className="text-xl font-bold text-white">
                      Event-Sourced Interview Replay
                    </h1>
                    <p className="text-xs text-slate-400">
                      Scrub chronologically across every state transition, code version, execution marker, and AI probe.
                    </p>
                  </div>
                  <span className="inline-flex items-center gap-1.5 text-xs px-3 py-1 rounded-full border border-emerald-500/30 bg-emerald-500/10 text-emerald-300">
                    <ShieldCheck className="h-3.5 w-3.5" />
                    {replay.integrity?.replay_verified
                      ? "Hash-Chain & Transcript Verified"
                      : "Integrity Warning"}
                  </span>
                </div>

                {timeline.length > 0 && (
                  <div className="space-y-2">
                    <input
                      type="range"
                      min={0}
                      max={Math.max(0, timeline.length - 1)}
                      value={selectedIdx}
                      onChange={(e) => setSelectedIdx(Number(e.target.value))}
                      className="w-full accent-indigo-500"
                    />
                    <div className="flex justify-between text-[11px] text-slate-400 font-mono">
                      <span>
                        Step {selectedIdx + 1} / {timeline.length}
                      </span>
                      <span>{activeStep?.timestamp}</span>
                    </div>
                  </div>
                )}
              </div>

              <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                {/* Chronological Timeline List */}
                <div className="rounded-2xl border border-borderSubtle bg-panel p-5 space-y-2.5 max-h-[540px] overflow-y-auto">
                  <h2 className="text-sm font-semibold text-white mb-2">
                    Unified Session Timeline ({timeline.length})
                  </h2>
                  {timeline.map((step, idx) => (
                    <button
                      key={`${step.kind}-${step.id}`}
                      type="button"
                      onClick={() => setSelectedIdx(idx)}
                      className={`w-full text-left rounded-xl border p-3 text-xs transition ${
                        idx === selectedIdx
                          ? "border-indigo-500 bg-indigo-500/15 text-white"
                          : "border-borderSubtle bg-surface/60 text-slate-300 hover:bg-surface"
                      }`}
                    >
                      <div className="flex items-center justify-between font-mono text-[10px] text-slate-400">
                        <span>
                          [{step.kind.toUpperCase()} #{step.sequence}]
                        </span>
                        <span>{new Date(step.timestamp).toLocaleTimeString()}</span>
                      </div>
                      <div className="mt-1 font-semibold">{step.title}</div>
                      {step.content && (
                        <div className="mt-1 text-slate-300 line-clamp-2">
                          {step.content}
                        </div>
                      )}
                    </button>
                  ))}
                </div>

                {/* Active Step & Code Snapshot Inspector */}
                <div className="rounded-2xl border border-borderSubtle bg-panel p-5 space-y-4 max-h-[540px] overflow-y-auto">
                  <h2 className="text-sm font-semibold text-white">
                    Step Detail &amp; Submission Snapshots
                  </h2>
                  {activeStep && (
                    <div className="rounded-xl border border-borderSubtle bg-obsidian p-4 text-xs space-y-2">
                      <div className="font-mono text-cyan-300">{activeStep.title}</div>
                      {activeStep.content && (
                        <p className="whitespace-pre-wrap text-slate-200 leading-relaxed">
                          {activeStep.content}
                        </p>
                      )}
                      {activeStep.payload && (
                        <pre className="font-mono text-[11px] text-slate-400 overflow-x-auto">
                          {JSON.stringify(activeStep.payload, null, 2)}
                        </pre>
                      )}
                    </div>
                  )}

                  <div className="space-y-3">
                    <div className="text-xs font-semibold text-slate-300">
                      Recorded Immutable Code Versions ({submissions.length})
                    </div>
                    {submissions.map((sub) => (
                      <div
                        key={sub.id}
                        className="rounded-xl border border-borderSubtle bg-surface/70 p-3.5 space-y-2 text-xs"
                      >
                        <div className="flex items-center justify-between">
                          <span className="font-mono font-semibold text-white">
                            v{sub.version_number} ({sub.language} · {sub.mode})
                          </span>
                          <span className="inline-flex items-center gap-1 text-[11px] text-emerald-300">
                            <CheckCircle2 className="h-3 w-3" />
                            {sub.status}
                          </span>
                        </div>
                        <pre className="rounded-lg bg-obsidian p-3 font-mono text-[11px] text-slate-300 overflow-x-auto">
                          {sub.source_code}
                        </pre>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            </>
          )}
        </div>
      </main>
    </div>
  );
}
