"use client";

import React, { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { FileSearch, Loader2, Play, Sparkles } from "lucide-react";
import { SidebarNav } from "@/components/dashboard/sidebar-nav";
import { useAuth } from "@/hooks/use-auth";
import { api, ApiError } from "@/lib/api-client";

const PRESET_JD = `Founding / Senior AI & ML Systems Engineer — LLM Infrastructure & Evaluation

Mandatory Requirements:
- Hands-on experience implementing Transformer causal self-attention, KV-cache memory optimization, and numerically stable softmax losses in Python.
- Proven experience building Hybrid RAG retrieval systems (BM25 + dense vector embeddings + Reciprocal Rank Fusion) and LoRA / PEFT fine-tuning pipelines.
- Strong grounding in probability calibration (ECE / Brier), benchmark design, and distributed systems rate limiting.

Nice to have:
- Stream processing watermarks, FastAPI / Next.js architecture, and container security isolation.`;

interface JDPlanItem {
  id: string;
  title: string;
  detected_role: string;
  interview_type: string;
  seniority_level: string;
  recommended_difficulty: string;
  recommended_duration_minutes: number;
  mandatory_skills: string[];
  optional_skills: string[];
  selected_question_slugs: string[];
  rubric_weights: Record<string, number>;
  status: string;
}

export default function JDBuilderPage() {
  const router = useRouter();
  const { user, loading } = useAuth();
  const [title, setTitle] = useState("Founding AI/ML Systems Engineer Interview Plan");
  const [jdText, setJdText] = useState(PRESET_JD);
  const [plans, setPlans] = useState<JDPlanItem[]>([]);
  const [analyzing, setAnalyzing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!loading && !user) router.replace("/login");
  }, [loading, user, router]);

  useEffect(() => {
    if (!user) return;
    api.jd
      .listPlans()
      .then((items) => setPlans(items as unknown as JDPlanItem[]))
      .catch(() => {});
  }, [user]);

  async function handleAnalyze(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setAnalyzing(true);
    try {
      const created = (await api.jd.analyze({
        title,
        raw_jd_text: jdText,
      })) as unknown as JDPlanItem;
      setPlans((prev) => [created, ...prev]);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to analyze JD.");
    } finally {
      setAnalyzing(false);
    }
  }

  async function handleLaunchPlan(planId: string) {
    const out = await api.jd.publishOrLaunch(planId);
    if (out.launched_interview_id) {
      router.push(`/interview/${out.launched_interview_id}`);
    }
  }

  if (loading || !user) return null;

  return (
    <div className="min-h-screen bg-obsidian flex">
      <SidebarNav />
      <main className="flex-1 p-8 overflow-y-auto">
        <div className="max-w-5xl mx-auto space-y-6">
          <div>
            <div className="text-xs uppercase tracking-widest text-emerald-400 font-semibold">
              Phase B · Job-Description Intelligence
            </div>
            <h1 className="mt-1 text-2xl font-bold text-white">
              Job-Description-to-Interview Creation Engine
            </h1>
            <p className="mt-1 text-sm text-slate-400">
              Extract mandatory vs optional competencies, calibrate seniority &amp; rubric weights, map verified problems, and launch an interview directly.
            </p>
          </div>

          {error && (
            <div className="rounded-xl border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-xs text-rose-200">
              {error}
            </div>
          )}

          <form
            onSubmit={handleAnalyze}
            className="rounded-2xl border border-borderSubtle bg-panel p-6 space-y-4"
          >
            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1">
                Assessment Plan Title
              </label>
              <input
                type="text"
                required
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                className="w-full rounded-xl border border-borderSubtle bg-surface px-3.5 py-2 text-sm text-white"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1">
                Raw Job Description
              </label>
              <textarea
                rows={8}
                required
                value={jdText}
                onChange={(e) => setJdText(e.target.value)}
                className="w-full rounded-xl border border-borderSubtle bg-surface px-3.5 py-2.5 text-xs font-mono text-slate-200"
              />
            </div>

            <button
              type="submit"
              disabled={analyzing}
              className="px-5 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 text-xs font-semibold text-white flex items-center gap-2"
            >
              {analyzing ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <Sparkles className="h-4 w-4" />
              )}
              Extract Competencies &amp; Generate Interview Plan
            </button>
          </form>

          <div className="space-y-4">
            {plans.map((p) => (
              <div
                key={p.id}
                className="rounded-2xl border border-borderSubtle bg-panel p-6 space-y-4"
              >
                <div className="flex flex-wrap items-start justify-between gap-4">
                  <div>
                    <div className="flex items-center gap-2">
                      <FileSearch className="h-4 w-4 text-cyan-400" />
                      <h2 className="text-base font-bold text-white">{p.title}</h2>
                    </div>
                    <div className="mt-1 text-xs text-slate-400">
                      Role: <strong className="text-white">{p.detected_role}</strong>{" "}
                      · Track:{" "}
                      <strong className="text-cyan-300">{p.interview_type}</strong> ·
                      Seniority: <strong>{p.seniority_level}</strong> ·{" "}
                      {p.recommended_difficulty} · {p.recommended_duration_minutes} min
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() => void handleLaunchPlan(p.id)}
                    className="px-4 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-xs font-semibold text-white flex items-center gap-1.5"
                  >
                    <Play className="h-3.5 w-3.5" />
                    Launch Interview from Plan
                  </button>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
                  <div>
                    <div className="font-semibold text-slate-300 mb-1.5">
                      Mandatory Competencies
                    </div>
                    <div className="flex flex-wrap gap-1.5">
                      {p.mandatory_skills.map((s) => (
                        <span
                          key={s}
                          className="px-2.5 py-1 rounded-lg bg-indigo-500/15 border border-indigo-500/30 text-indigo-200"
                        >
                          {s}
                        </span>
                      ))}
                    </div>
                  </div>

                  <div>
                    <div className="font-semibold text-slate-300 mb-1.5">
                      Mapped Verified Problem Slugs
                    </div>
                    <div className="flex flex-wrap gap-1.5 font-mono">
                      {p.selected_question_slugs.map((slug) => (
                        <span
                          key={slug}
                          className="px-2.5 py-1 rounded-lg bg-surface border border-borderSubtle text-cyan-300"
                        >
                          {slug}
                        </span>
                      ))}
                    </div>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      </main>
    </div>
  );
}
