"use client";

import React from "react";
import Link from "next/link";
import { SidebarNav } from "@/components/dashboard/sidebar-nav";
import { useAuth } from "@/hooks/use-auth";

export default function ReportsPage() {
  const { user, loading } = useAuth();
  if (loading || !user) return null;

  return (
    <div className="min-h-screen bg-obsidian flex">
      <SidebarNav />
      <main className="flex-1 p-8">
        <div className="max-w-4xl mx-auto rounded-2xl border border-borderSubtle bg-panel p-8">
          <div className="text-xs font-semibold uppercase tracking-widest text-indigo-400">
            Module 10 & 12 · Milestone 4
          </div>
          <h1 className="mt-1 text-2xl font-bold text-white">
            Evidence-Backed Evaluation & Performance Reports
          </h1>
          <p className="mt-2 text-sm text-slate-400 leading-relaxed">
            In Sprint 1, every code submission and deterministic execution result is
            stored with versioned SHA-256 provenance so the three-layer AI Evaluation
            Engine and Replay Timeline can audit sessions in Milestone 4.
          </p>
          <div className="mt-6">
            <Link
              href="/dashboard"
              className="inline-flex px-4 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-xs font-semibold text-white transition"
            >
              Back to Problem Repository
            </Link>
          </div>
        </div>
      </main>
    </div>
  );
}
