"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowRight, FolderGit2, Play } from "lucide-react";
import { SidebarNav } from "@/components/dashboard/sidebar-nav";
import { useRoleGuard } from "@/hooks/use-role-guard";
import { CANDIDATE_ROLES } from "@/lib/roles";
import { api } from "@/lib/api-client";

export default function RepoLabIndexPage() {
  const router = useRouter();
  const { user, loading, authorized } = useRoleGuard(CANDIDATE_ROLES);
  const [templates, setTemplates] = useState<
    Array<{ slug: string; title: string; track: string; difficulty: string; summary: string; file_count: number }>
  >([]);
  const [sessions, setSessions] = useState<Array<Record<string, unknown>>>([]);

  useEffect(() => {
    if (!user) return;
    Promise.all([api.repoWorkspaces.templates(), api.repoWorkspaces.list()])
      .then(([tmpls, sess]) => {
        setTemplates(tmpls);
        setSessions(sess);
      })
      .catch(() => {});
  }, [user]);

  async function handleStartRepo(slug: string) {
    const created = await api.repoWorkspaces.create(slug);
    router.push(`/repo-lab/${String(created.id)}`);
  }

  if (loading || !authorized || !user) return null;

  return (
    <div className="min-h-screen bg-obsidian flex">
      <SidebarNav />
      <main className="flex-1 p-8 overflow-y-auto">
        <div className="max-w-5xl mx-auto space-y-6">
          <div>
            <div className="text-xs uppercase tracking-widest text-cyan-400 font-semibold">
              Phase C · Repository-Based Agentic Interviews
            </div>
            <h1 className="mt-1 text-2xl font-bold text-white">
              Multi-File Git Repository Development Labs
            </h1>
            <p className="mt-1 text-sm text-slate-400">
              Clone an isolated multi-file Git workspace, run pytest suites, inspect real git diffs &amp; commits, and collaborate with the controlled Repository Coding Agent while tracking candidate-vs-AI line provenance.
            </p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {templates.map((t) => (
              <div
                key={t.slug}
                className="rounded-2xl border border-borderSubtle bg-panel p-6 flex flex-col justify-between space-y-4"
              >
                <div>
                  <div className="flex items-center justify-between text-xs">
                    <span className="px-2 py-0.5 rounded bg-cyan-500/15 text-cyan-300 font-semibold">
                      {t.track} · {t.difficulty}
                    </span>
                    <span className="text-slate-400 font-mono">{t.file_count} files</span>
                  </div>
                  <h2 className="mt-2 text-lg font-bold text-white">{t.title}</h2>
                  <p className="mt-1.5 text-xs text-slate-400 leading-relaxed">
                    {t.summary}
                  </p>
                </div>

                <button
                  type="button"
                  onClick={() => void handleStartRepo(t.slug)}
                  className="w-full py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-xs font-semibold text-white flex items-center justify-center gap-2"
                >
                  <Play className="h-3.5 w-3.5" />
                  Initialize Isolated Git Workspace
                </button>
              </div>
            ))}
          </div>

          {sessions.length > 0 && (
            <section className="rounded-2xl border border-borderSubtle bg-panel p-6 space-y-3">
              <h3 className="text-sm font-semibold text-white">
                Active Repository Workspaces
              </h3>
              <div className="divide-y divide-borderSubtle text-xs">
                {sessions.map((s) => (
                  <div
                    key={String(s.id)}
                    className="py-3 flex items-center justify-between gap-4"
                  >
                    <div className="flex items-center gap-2">
                      <FolderGit2 className="h-4 w-4 text-cyan-400" />
                      <span className="font-semibold text-white">{String(s.title)}</span>
                      <span className="font-mono text-slate-400">
                        HEAD {String(s.latest_commit_sha)}
                      </span>
                    </div>
                    <Link
                      href={`/repo-lab/${String(s.id)}`}
                      className="px-3.5 py-1.5 rounded-lg border border-borderSubtle bg-surface hover:border-cyan-500 text-slate-200 flex items-center gap-1"
                    >
                      Open IDE
                      <ArrowRight className="h-3.5 w-3.5" />
                    </Link>
                  </div>
                ))}
              </div>
            </section>
          )}
        </div>
      </main>
    </div>
  );
}
