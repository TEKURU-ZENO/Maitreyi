"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  BarChart3,
  BookOpen,
  Building2,
  CheckSquare,
  Cpu,
  FileSearch,
  FileText,
  FolderGit2,
  LayoutDashboard,
  LogOut,
  Settings,
  Sparkles,
} from "lucide-react";
import { useAuth } from "@/hooks/use-auth";
import { api } from "@/lib/api-client";
import type { LLMRuntimeStatus } from "@/types/api";

const NAV_ITEMS = [
  { href: "/showcase", label: "Founder Showcase", icon: Sparkles },
  { href: "/dashboard", label: "Overview & 30-Problem Bank", icon: LayoutDashboard },
  { href: "/jd-builder", label: "JD-to-Interview Engine", icon: FileSearch },
  { href: "/repo-lab", label: "Agentic Git Repo IDE", icon: FolderGit2 },
  { href: "/practice/causal-scaled-dot-product-attention", label: "AI/ML Workspace", icon: BookOpen },
  { href: "/reports", label: "6-Intelligence Reports", icon: FileText },
  { href: "/analytics", label: "Skill Intelligence", icon: BarChart3 },
  { href: "/recruiter", label: "Recruiter Platform", icon: Building2 },
  { href: "/checklist", label: "Master Build Tracker", icon: CheckSquare },
  { href: "/settings", label: "Profile & Privacy", icon: Settings },
];

export function SidebarNav() {
  const pathname = usePathname();
  const { user, logout } = useAuth();
  const [llmStatus, setLlmStatus] = useState<LLMRuntimeStatus | null>(null);

  useEffect(() => {
    api.observability.llmStatus().then(setLlmStatus).catch(() => {});
  }, []);

  return (
    <aside className="w-64 shrink-0 border-r border-borderSubtle bg-panel/90 flex flex-col justify-between min-h-screen">
      <div>
        <div className="h-16 px-5 flex items-center gap-3 border-b border-borderSubtle">
          <Link href="/dashboard" className="flex items-center gap-3">
            <div className="h-8 w-8 rounded-lg bg-gradient-to-br from-indigo-500 to-cyan-400 flex items-center justify-center font-bold text-slate-950 text-sm">
              M
            </div>
            <div>
              <div className="text-sm font-semibold tracking-wider text-white">
                MAITREYI
              </div>
              <div className="text-[11px] text-indigo-400">Interview Intelligence</div>
            </div>
          </Link>
        </div>

        {llmStatus && (
          <div className="mx-3 mt-3 rounded-xl border border-borderSubtle bg-obsidian/70 px-3 py-2 text-[11px]">
            <div className="flex items-center gap-1.5 font-semibold">
              <Cpu
                className={`h-3.5 w-3.5 shrink-0 ${
                  llmStatus.is_live_neural_llm ? "text-emerald-400" : "text-amber-400"
                }`}
              />
              <span
                className={
                  llmStatus.is_live_neural_llm ? "text-emerald-300" : "text-amber-300"
                }
              >
                {llmStatus.tier === "cloud"
                  ? "Live Cloud LLM"
                  : llmStatus.tier === "local_llm"
                    ? "Live Local LLM"
                    : "Heuristic Fallback"}
              </span>
            </div>
            <div className="mt-0.5 font-mono text-[10px] text-slate-400 truncate" title={llmStatus.status_label}>
              {llmStatus.provider} · {llmStatus.active_model}
            </div>
          </div>
        )}

        <nav className="p-3 space-y-0.5">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active =
              pathname === item.href ||
              (item.href !== "/dashboard" &&
                pathname.startsWith(item.href.split("/").slice(0, 2).join("/")));
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`flex items-center gap-2.5 px-3 py-2 rounded-xl text-xs font-medium transition ${
                  active
                    ? "bg-indigo-600/20 text-indigo-300 border border-indigo-500/30"
                    : "text-slate-400 hover:text-slate-100 hover:bg-surface"
                }`}
              >
                <Icon className="h-4 w-4 shrink-0" />
                <span className="truncate">{item.label}</span>
              </Link>
            );
          })}
        </nav>
      </div>

      <div className="p-4 border-t border-borderSubtle">
        {user && (
          <div className="mb-3 px-2">
            <div className="text-xs font-medium text-white truncate">
              {user.full_name}
            </div>
            <div className="text-[11px] text-slate-400 truncate">
              {user.target_role} · {user.experience_level} · {user.role}
            </div>
          </div>
        )}
        <button
          type="button"
          onClick={logout}
          className="w-full flex items-center gap-2.5 px-3 py-2 rounded-xl text-xs font-medium text-slate-400 hover:text-rose-300 hover:bg-rose-500/10 transition"
        >
          <LogOut className="h-4 w-4" />
          Sign Out
        </button>
      </div>
    </aside>
  );
}
