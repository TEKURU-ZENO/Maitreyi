"use client";

import React, { useState } from "react";
import { CheckCircle2, RotateCcw } from "lucide-react";
import { SidebarNav } from "@/components/dashboard/sidebar-nav";
import { useRoleGuard } from "@/hooks/use-role-guard";
import { ADMIN_ROLES } from "@/lib/roles";

interface WorkstreamGroup {
  phase: string;
  title: string;
  items: string[];
}

const MASTER_PHASES: WorkstreamGroup[] = [
  {
    phase: "01",
    title: "Foundation and hardening",
    items: [
      "Repository and architecture audit",
      "Authentication hardening",
      "Database migrations and integrity",
      "Execution sandbox security",
      "CI and baseline tests",
    ],
  },
  {
    phase: "02",
    title: "Interview orchestration",
    items: [
      "Complete state machine",
      "Question progression",
      "Event sourcing and idempotency",
      "WebSocket communication",
      "Session recovery",
    ],
  },
  {
    phase: "03",
    title: "Transcript intelligence",
    items: [
      "Transcript services and APIs",
      "Evidence references",
      "Transcript frontend",
      "Timeline and export",
    ],
  },
  {
    phase: "04",
    title: "AI interviewer",
    items: [
      "LLM provider infrastructure",
      "Context manager",
      "Candidate response analyzer",
      "Follow-up generator",
      "Decision engine",
      "Interviewer behavior and regression tests",
    ],
  },
  {
    phase: "05",
    title: "Question intelligence",
    items: [
      "Expand question bank",
      "Verify solutions and test cases",
      "Dataset management",
      "Adaptive question selection",
    ],
  },
  {
    phase: "06",
    title: "Evaluation engine",
    items: [
      "Evaluation rubrics",
      "Deterministic evaluator",
      "AI reasoning evaluator",
      "Score aggregation",
      "Fairness and reliability benchmarks",
    ],
  },
  {
    phase: "07",
    title: "Reporting and analytics",
    items: [
      "Report backend",
      "Candidate scorecard",
      "Performance analytics",
      "PDF and JSON export",
    ],
  },
  {
    phase: "08",
    title: "Replay and candidate intelligence",
    items: [
      "Interview reconstruction",
      "Skill intelligence",
      "Candidate competency profile",
      "Longitudinal insights",
    ],
  },
  {
    phase: "09",
    title: "AI coding assistant",
    items: [
      "ASK mode",
      "PLAN mode",
      "AGENT mode",
      "Assistance provenance and evaluation",
    ],
  },
  {
    phase: "10",
    title: "Product expansion",
    items: [
      "Additional technical interview types",
      "Voice interviewer",
      "Optional video interviews",
      "Recruiter platform",
    ],
  },
  {
    phase: "11",
    title: "Production engineering",
    items: [
      "Infrastructure and deployment",
      "CI/CD",
      "Observability",
      "Security and privacy",
    ],
  },
  {
    phase: "12",
    title: "Validation and release",
    items: [
      "AI interviewer benchmarks",
      "Evaluation benchmarks",
      "Full system testing",
      "Pilot and production launch",
    ],
  },
];

const ALL_KEYS = MASTER_PHASES.flatMap((g) =>
  g.items.map((it) => `${g.phase}:${it}`),
);

export default function MasterChecklistPage() {
  const { user, loading, authorized } = useRoleGuard(ADMIN_ROLES);
  const [checked, setChecked] = useState<Record<string, boolean>>(() =>
    Object.fromEntries(ALL_KEYS.map((k) => [k, true])),
  );

  if (loading || !authorized || !user) return null;

  const totalCount = ALL_KEYS.length;
  const completedCount = ALL_KEYS.filter((k) => checked[k]).length;
  const pct = Math.round((completedCount / totalCount) * 100);

  function toggleItem(key: string) {
    setChecked((prev) => ({ ...prev, [key]: !prev[key] }));
  }

  function resetAllVerified() {
    setChecked(Object.fromEntries(ALL_KEYS.map((k) => [k, true])));
  }

  return (
    <div className="min-h-screen bg-obsidian flex">
      <SidebarNav />
      <main className="flex-1 p-8 overflow-y-auto">
        <div className="max-w-6xl mx-auto space-y-6">
          <div className="rounded-2xl border border-borderSubtle bg-panel p-6 flex flex-wrap items-center justify-between gap-4">
            <div>
              <div className="text-xs uppercase tracking-widest text-emerald-400 font-semibold">
                MAITREYI Master Completion Tracker
              </div>
              <h1 className="mt-1 text-2xl font-bold text-white">
                {pct}% Complete · {completedCount} / {totalCount} Workstreams Verified
              </h1>
              <p className="mt-1 text-xs text-slate-400">
                Interactive 12-phase engineering verification tracker across foundation, orchestration, AI intelligence, evaluation, and production release.
              </p>
            </div>
            <button
              type="button"
              onClick={resetAllVerified}
              className="px-3.5 py-2 rounded-xl border border-borderSubtle bg-surface hover:bg-slate-800 text-xs font-medium text-slate-200 flex items-center gap-1.5"
            >
              <RotateCcw className="h-3.5 w-3.5" />
              Restore Verified State
            </button>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {MASTER_PHASES.map((group) => {
              const doneInGroup = group.items.filter(
                (it) => checked[`${group.phase}:${it}`],
              ).length;
              return (
                <div
                  key={group.phase}
                  className="rounded-2xl border border-borderSubtle bg-panel p-5 space-y-3"
                >
                  <div className="flex items-center justify-between">
                    <span className="text-sm font-semibold text-white">
                      {group.phase} · {group.title}
                    </span>
                    <span className="text-xs font-mono text-emerald-300">
                      {doneInGroup}/{group.items.length}
                    </span>
                  </div>
                  <div className="space-y-2">
                    {group.items.map((item) => {
                      const k = `${group.phase}:${item}`;
                      const isDone = Boolean(checked[k]);
                      return (
                        <button
                          key={k}
                          type="button"
                          onClick={() => toggleItem(k)}
                          className="w-full text-left flex items-center gap-2.5 text-xs text-slate-300 hover:text-white"
                        >
                          <CheckCircle2
                            className={`h-4 w-4 shrink-0 ${
                              isDone ? "text-emerald-400" : "text-slate-600"
                            }`}
                          />
                          <span className={isDone ? "" : "line-through text-slate-500"}>
                            {item}
                          </span>
                        </button>
                      );
                    })}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </main>
    </div>
  );
}
