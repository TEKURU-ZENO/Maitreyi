"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  BarChart3,
  BookOpen,
  Building2,
  CheckSquare,
  FileText,
  LayoutDashboard,
  LogOut,
  Settings,
} from "lucide-react";
import { useAuth } from "@/hooks/use-auth";

const NAV_ITEMS = [
  { href: "/dashboard", label: "Overview & Library", icon: LayoutDashboard },
  { href: "/practice/two-sum", label: "Coding Workspace", icon: BookOpen },
  { href: "/reports", label: "Scorecards & Reports", icon: FileText },
  { href: "/analytics", label: "Skill Intelligence", icon: BarChart3 },
  { href: "/recruiter", label: "Recruiter Platform", icon: Building2 },
  { href: "/checklist", label: "12-Phase Checklist", icon: CheckSquare },
  { href: "/settings", label: "Profile & Privacy", icon: Settings },
];

export function SidebarNav() {
  const pathname = usePathname();
  const { user, logout } = useAuth();

  return (
    <aside className="w-64 shrink-0 border-r border-borderSubtle bg-panel/90 flex flex-col justify-between min-h-screen">
      <div>
        <div className="h-16 px-6 flex items-center gap-3 border-b border-borderSubtle">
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

        <nav className="p-4 space-y-1">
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
                className={`flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-sm font-medium transition ${
                  active
                    ? "bg-indigo-600/20 text-indigo-300 border border-indigo-500/30"
                    : "text-slate-400 hover:text-slate-100 hover:bg-surface"
                }`}
              >
                <Icon className="h-4 w-4" />
                {item.label}
              </Link>
            );
          })}
        </nav>
      </div>

      <div className="p-4 border-t border-borderSubtle">
        {user && (
          <div className="mb-3 px-2">
            <div className="text-sm font-medium text-white truncate">
              {user.full_name}
            </div>
            <div className="text-xs text-slate-400 truncate">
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
