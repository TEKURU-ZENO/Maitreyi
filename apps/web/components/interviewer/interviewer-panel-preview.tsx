"use client";

import React from "react";
import { BrainCircuit, CheckCircle2, Lock } from "lucide-react";
import type { ExecutionResultResponse } from "@/types/api";

interface Props {
  questionTitle: string;
  expectedComplexity: { time: string; space: string };
  latestResult: ExecutionResultResponse | null;
}

export function InterviewerPanelPreview({
  questionTitle,
  expectedComplexity,
  latestResult,
}: Props) {
  return (
    <aside className="w-80 shrink-0 border-l border-borderSubtle bg-panel flex flex-col justify-between">
      <div className="p-4 space-y-4 overflow-y-auto">
        <div className="flex items-center gap-2.5 border-b border-borderSubtle pb-3">
          <div className="h-7 w-7 rounded-lg bg-cyan-500/15 text-cyan-300 flex items-center justify-center">
            <BrainCircuit className="h-4 w-4" />
          </div>
          <div>
            <div className="text-xs font-semibold text-white">
              MAITREYI — Interviewer
            </div>
            <div className="text-[11px] text-cyan-400">
              Observation & Context Feed
            </div>
          </div>
        </div>

        <div className="rounded-xl border border-borderSubtle bg-surface/80 p-3.5 text-xs text-slate-300 leading-relaxed space-y-2">
          <div className="font-semibold text-indigo-300">Problem Brief</div>
          <p>
            Focus on clean correctness first for{" "}
            <span className="text-white font-medium">{questionTitle}</span>, then
            verify edge cases against the target complexity of{" "}
            <code className="text-cyan-300">{expectedComplexity.time}</code> time
            and <code className="text-cyan-300">{expectedComplexity.space}</code>{" "}
            space.
          </p>
        </div>

        {latestResult ? (
          <div className="rounded-xl border border-cyan-500/30 bg-cyan-500/10 p-3.5 text-xs space-y-1.5">
            <div className="flex items-center gap-1.5 font-semibold text-cyan-300">
              <CheckCircle2 className="h-3.5 w-3.5" />
              Latest Execution Observed
            </div>
            <p className="text-slate-300">
              Verdict:{" "}
              <span className="font-mono font-semibold text-white">
                {latestResult.verdict}
              </span>{" "}
              ({latestResult.passed_count}/{latestResult.total_count} tests in{" "}
              {latestResult.runtime_ms} ms).
            </p>
            {latestResult.verdict === "ACCEPTED" && (
              <p className="text-slate-300 pt-1">
                Reflection prompt: Can you justify the time &amp; space trade-off of
                your chosen data structure under worst-case constraints?
              </p>
            )}
          </div>
        ) : (
          <div className="rounded-xl border border-borderSubtle bg-obsidian/60 p-3.5 text-xs text-slate-400">
            Waiting for your first test run or code submission...
          </div>
        )}
      </div>

      <div className="p-4 border-t border-borderSubtle bg-obsidian/50">
        <div className="flex items-center gap-2 text-[11px] text-slate-400">
          <Lock className="h-3.5 w-3.5 text-indigo-400 shrink-0" />
          <span>
            Interactive multi-turn AI Interviewer dialogue unlocks in Milestone 3
            (Module 06).
          </span>
        </div>
      </div>
    </aside>
  );
}
