"use client";

import React, { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { ShieldCheck } from "lucide-react";
import { api, ApiError } from "@/lib/api-client";
import type { ReportResponse } from "@/types/api";

export default function SharedReportPage() {
  const params = useParams<{ token: string }>();
  const [report, setReport] = useState<ReportResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!params?.token) return;
    api.reports
      .getShared(params.token)
      .then(setReport)
      .catch((err) =>
        setError(err instanceof ApiError ? err.message : "Share link expired or invalid."),
      );
  }, [params?.token]);

  return (
    <div className="min-h-screen bg-obsidian text-slate-100 p-8">
      <div className="max-w-4xl mx-auto space-y-6">
        {error ? (
          <div className="rounded-2xl border border-rose-500/40 bg-rose-500/10 p-8 text-center text-sm text-rose-200">
            {error}
          </div>
        ) : !report ? (
          <div className="p-12 text-center text-sm text-slate-400">
            Verifying shared MAITREYI report...
          </div>
        ) : (
          <div className="rounded-2xl border border-borderSubtle bg-panel p-8 space-y-6">
            <div className="flex items-center justify-between">
              <div>
                <div className="inline-flex items-center gap-1.5 text-xs text-emerald-300 bg-emerald-500/10 border border-emerald-500/30 px-2.5 py-0.5 rounded-full">
                  <ShieldCheck className="h-3.5 w-3.5" />
                  Candidate-Consented Shared Assessment
                </div>
                <h1 className="mt-2 text-2xl font-bold text-white">
                  MAITREYI Scorecard · {report.payload.summary.job_role} (
                  {report.payload.summary.interview_type})
                </h1>
              </div>
              <div className="text-3xl font-bold text-white">
                {report.payload.summary.overall_score}/100
              </div>
            </div>

            <p className="text-xs text-slate-400">
              {report.payload.methodology_disclosure}
            </p>

            <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 text-xs">
              {Object.entries(report.payload.dimension_scores).map(([k, v]) => (
                <div
                  key={k}
                  className="rounded-xl border border-borderSubtle bg-surface p-3"
                >
                  <div className="text-slate-400 capitalize">
                    {k.replace(/_/g, " ")}
                  </div>
                  <div className="mt-1 text-lg font-bold text-white">{v}/100</div>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
