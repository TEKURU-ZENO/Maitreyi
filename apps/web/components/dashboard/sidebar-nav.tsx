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
import {
  ADMIN_ROLES,
  ALL_ROLES,
  CANDIDATE_ROLES,
  RECRUITER_ROLES,
  hasRole,
  isRecruiterSide,
  roleLabel,
  workspaceLabel,
  type AccountRole,
} from "@/lib/roles";

interface NavItem {
  href: string;
  label: string;
  icon: typeof LayoutDashboard;
  roles: AccountRole[];
  section: "candidate" | "recruiter" | "shared";
}

const NAV_ITEMS: NavItem[] = [
  { href: "/showcase", label: "Founder Showcase", icon: Sparkles, roles: ALL_ROLES, section: "shared" },
  // Candidate (interviewee) workspace
  { href: "/dashboard", label: "Overview & Problem Bank", icon: LayoutDashboard, roles: CANDIDATE_ROLES, section: "candidate" },
  { href: "/practice/causal-scaled-dot-product-attention", label: "AI/ML Workspace", icon: BookOpen, roles: CANDIDATE_ROLES, section: "candidate" },
  { href: "/repo-lab", label: "Agentic Git Repo IDE", icon: FolderGit2, roles: CANDIDATE_ROLES, section: "candidate" },
  // Recruiter (interviewer) workspace
  { href: "/recruiter", label: "Recruiter Platform", icon: Building2, roles: RECRUITER_ROLES, section: "recruiter" },
  { href: "/jd-builder", label: "JD-to-Interview Engine", icon: FileSearch, roles: RECRUITER_ROLES, section: "recruiter" },
  // Shared
  { href: "/reports", label: "Intelligence Reports", icon: FileText, roles: ALL_ROLES, section: "shared" },
  { href: "/analytics", label: "Skill Intelligence", icon: BarChart3, roles: ALL_ROLES, section: "shared" },
  { href: "/checklist", label: "Master Build Tracker", icon: CheckSquare, roles: ADMIN_ROLES, section: "shared" },
  { href: "/settings", label: "Profile & Privacy", icon: Settings, roles: ALL_ROLES, section: "shared" },
];

export function SidebarNav() {
  const pathname = usePathname();
  const { user, logout } = useAuth();
  const [llmStatus, setLlmStatus] = useState<LLMRuntimeStatus | null>(null);

  useEffect(() => {
    api.observability.llmStatus().then(setLlmStatus).catch(() => {});
  }, []);

  return (
    <aside className="w-64 shrink-0 border-r border-borderSubtle bg-panel/80 backdrop-blur-sm flex flex-col justify-between min-h-screen">
      <div>
        <div className="h-[4.5rem] px-5 flex items-center gap-3 border-b border-borderSubtle">
          <Link href="/dashboard" className="flex items-center gap-3">
            <div className="h-9 w-9 rounded-xl bg-gold-sheen flex items-center justify-center font-display font-semibold text-ink text-base shadow-gold-sm">
              M
            </div>
            <div>
              <div className="font-display text-base font-semibold tracking-tight text-ivory">
                Maitreyi
              </div>
              <div className="text-[10px] uppercase tracking-[0.18em] text-indigo-300/70">
                {workspaceLabel(user?.role)}
              </div>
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

        <nav className="p-3 space-y-4">
          {(
            [
              { key: "candidate", label: "Candidate" },
              { key: "recruiter", label: "Hiring" },
              { key: "shared", label: "General" },
            ] as const
          ).map((group) => {
            const items = NAV_ITEMS.filter(
              (item) =>
                item.section === group.key && hasRole(user?.role, item.roles),
            );
            if (items.length === 0) return null;
            return (
              <div key={group.key} className="space-y-0.5">
                <div className="px-3 pb-1.5 text-[10px] font-semibold uppercase tracking-[0.18em] text-ivory/30">
                  {group.label}
                </div>
                {items.map((item) => {
                  const Icon = item.icon;
                  const active =
                    pathname === item.href ||
                    (item.href !== "/dashboard" &&
                      pathname.startsWith(
                        item.href.split("/").slice(0, 2).join("/"),
                      ));
                  const label =
                    item.href === "/reports"
                      ? isRecruiterSide(user?.role)
                        ? "Candidate Reports"
                        : "My Reports"
                      : item.label;
                  return (
                    <Link
                      key={item.href}
                      href={item.href}
                      className={`group relative flex items-center gap-2.5 px-3 py-2.5 rounded-xl text-xs font-medium transition-all duration-200 ${
                        active
                          ? "bg-indigo-500/10 text-indigo-200 border border-indigo-500/25"
                          : "text-ivory/55 hover:text-ivory hover:bg-surface/70 border border-transparent"
                      }`}
                    >
                      {active && (
                        <span className="absolute left-0 top-1/2 -translate-y-1/2 h-5 w-0.5 rounded-full bg-gold-sheen" />
                      )}
                      <Icon
                        className={`h-4 w-4 shrink-0 transition-colors ${
                          active
                            ? "text-indigo-300"
                            : "text-ivory/40 group-hover:text-ivory/70"
                        }`}
                      />
                      <span className="truncate">{label}</span>
                    </Link>
                  );
                })}
              </div>
            );
          })}
        </nav>
      </div>

      <div className="p-4 border-t border-borderSubtle">
        {user && (
          <div className="mb-3 px-2">
            <div className="flex items-center gap-2">
              <span className="text-xs font-medium text-ivory truncate">
                {user.full_name}
              </span>
              <span className="shrink-0 rounded-full border border-indigo-500/30 bg-indigo-500/10 px-2 py-0.5 text-[10px] font-medium tracking-wide text-indigo-200">
                {roleLabel(user.role)}
              </span>
            </div>
            <div className="mt-0.5 text-[11px] text-ivory/40 truncate">
              {isRecruiterSide(user.role)
                ? "Interviewer · reviews scorecards"
                : `${user.target_role} · ${user.experience_level}`}
            </div>
          </div>
        )}
        <button
          type="button"
          onClick={logout}
          className="w-full flex items-center gap-2.5 px-3 py-2 rounded-xl text-xs font-medium text-ivory/50 hover:text-rose-300 hover:bg-rose-500/10 transition-colors"
        >
          <LogOut className="h-4 w-4" />
          Sign out
        </button>
      </div>
    </aside>
  );
}
