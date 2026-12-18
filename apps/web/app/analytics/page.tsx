"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowRight, Sparkles, TrendingUp } from "lucide-react";
import { SidebarNav } from "@/components/dashboard/sidebar-nav";
import { useAuth } from "@/hooks/use-auth";
import { api } from "@/lib/api-client";
import type { CandidateIntelligenceResponse } from "@/types/api";

export default function SkillIntelligencePage() {
  const router = useRouter();
  const { user, loading } = useAuth();
  const [data, setData] = useState<CandidateIntelligenceResponse | null>(null);

  useEffect(() => {
    if (!loading && !user) router.replace("/login");
  }, [loading, user, router]);

  useEffect(() => {
    if (!user) return;
    api.candidates.getIntelligence().then(setData).catch(() => {});
  }, [user]);

  if (loading || !user) return null;

  return (
    <div className="min-h-screen bg-obsidian flex">
      <SidebarNav />
      <main className="flex-1 p-8 overflow-y-auto">
        <div className="max-w-6xl mx-auto space-y-6">
          <div>
            <div className="text-xs uppercase tracking-widest text-cyan-400 font-semibold">
              Phase 07.3 &amp; 08 · Candidate Intelligence
            </div>
            <h1 className="mt-1 text-2xl font-bold text-white">
              Longitudinal Competency &amp; Skill Intelligence
            </h1>
            <p className="mt-1 text-sm text-slate-400">
              Confidence-aware skill taxonomy estimation, historical progression, and adaptive practice targeting.
            </p>
          </div>

          {data && (
            <>
              <div className="grid grid-cols-1 sm:grid-cols-4 gap-4">
                <div className="rounded-2xl border border-borderSubtle bg-panel p-5">
                  <div className="text-xs text-slate-400">Average Rubric Score</div>
                  <div className="mt-2 text-2xl font-bold text-white">
                    {data.average_overall_score}/100
                  </div>
                </div>
                <div className="rounded-2xl border border-borderSubtle bg-panel p-5">
                  <div className="text-xs text-slate-400 flex items-center justify-between">
                    <span>Improvement Delta</span>
                    <TrendingUp className="h-4 w-4 text-emerald-400" />
                  </div>
                  <div className="mt-2 text-2xl font-bold text-emerald-300">
                    {data.longitudinal_improvement_delta >= 0 ? "+" : ""}
                    {data.longitudinal_improvement_delta}
                  </div>
                </div>
                <div className="rounded-2xl border border-borderSubtle bg-panel p-5">
                  <div className="text-xs text-slate-400">Evaluated Sessions</div>
                  <div className="mt-2 text-2xl font-bold text-white">
                    {data.evaluated_interviews_count}
                  </div>
                </div>
                <div className="rounded-2xl border border-borderSubtle bg-panel p-5">
                  <div className="text-xs text-slate-400">Verified Problems Solved</div>
                  <div className="mt-2 text-2xl font-bold text-white">
                    {data.solved_questions_count}
                  </div>
                </div>
              </div>

              <section className="rounded-2xl border border-borderSubtle bg-panel p-6 space-y-4">
                <h2 className="text-base font-semibold text-white">
                  Confidence-Aware Skill Taxonomy Proficiencies
                </h2>
                {data.skill_proficiencies.length === 0 ? (
                  <p className="text-xs text-slate-400">
                    Submit solutions across verified problems to populate skill confidence estimates.
                  </p>
                ) : (
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    {data.skill_proficiencies.map((sp) => (
                      <div
                        key={sp.skill}
                        className="rounded-xl border border-borderSubtle bg-surface/60 p-3.5 space-y-1.5"
                      >
                        <div className="flex items-center justify-between text-xs">
                          <span className="font-semibold text-white">
                            {sp.skill}{" "}
                            <span className="text-slate-400 font-normal">
                              ({sp.category})
                            </span>
                          </span>
                          <span className="font-mono text-cyan-300">
                            {sp.proficiency_score}% · conf {Math.round(sp.confidence * 100)}%
                          </span>
                        </div>
                        <div className="h-2 rounded-full bg-obsidian overflow-hidden">
                          <div
                            className="h-full bg-gradient-to-r from-indigo-500 to-emerald-400"
                            style={{ width: `${sp.proficiency_score}%` }}
                          />
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </section>

              <section className="rounded-2xl border border-borderSubtle bg-panel p-6 space-y-4">
                <div className="flex items-center gap-2">
                  <Sparkles className="h-4 w-4 text-indigo-400" />
                  <h2 className="text-base font-semibold text-white">
                    Adaptive Practice Recommendations
                  </h2>
                </div>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                  {data.recommended_practice.map((rec) => (
                    <div
                      key={rec.code}
                      className="rounded-xl border border-borderSubtle bg-surface/70 p-4 flex items-center justify-between gap-3"
                    >
                      <div>
                        <div className="text-sm font-semibold text-white">
                          {rec.code}: {rec.title}
                        </div>
                        <div className="text-xs text-slate-400 mt-0.5">
                          {rec.reason}
                        </div>
                      </div>
                      <Link
                        href={`/practice/${rec.slug}`}
                        className="px-3 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-xs font-semibold text-white flex items-center gap-1 shrink-0"
                      >
                        Practice
                        <ArrowRight className="h-3.5 w-3.5" />
                      </Link>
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
