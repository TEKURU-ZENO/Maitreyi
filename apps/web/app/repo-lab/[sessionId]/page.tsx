"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import {
  ArrowLeft,
  Check,
  FileCode,
  GitBranch,
  GitCommit,
  Loader2,
  Play,
  RotateCcw,
  Save,
  Sparkles,
  X,
} from "lucide-react";
import { MonacoCodeEditor } from "@/components/editor/monaco-code-editor";
import { useAuth } from "@/hooks/use-auth";
import { api, ApiError } from "@/lib/api-client";

export default function RepoLabWorkspacePage() {
  const params = useParams<{ sessionId: string }>();
  const router = useRouter();
  const { user, loading: authLoading } = useAuth();

  const [title, setTitle] = useState("Repository Workspace");
  const [files, setFiles] = useState<string[]>([]);
  const [activeFile, setActiveFile] = useState<string>("");
  const [content, setContent] = useState<string>("");
  const [gitInfo, setGitInfo] = useState<{
    head_commit: string;
    status_short: string;
    unified_diff: string;
    commits: string[];
    provenance_summary: Record<string, number>;
  } | null>(null);
  const [commitMsg, setCommitMsg] = useState("Fix module bug");
  const [testResult, setTestResult] = useState<{
    verdict: string;
    passed: number;
    failed: number;
    output: string;
  } | null>(null);
  const [runningTests, setRunningTests] = useState(false);
  const [saving, setSaving] = useState(false);
  const [agentPrompt, setAgentPrompt] = useState("");
  const [agentBusy, setAgentBusy] = useState(false);
  const [agentAction, setAgentAction] = useState<{
    id: string;
    target_file: string;
    plan_markdown: string;
    unified_diff: string;
    decision: string;
  } | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!authLoading && !user) router.replace("/login");
  }, [authLoading, user, router]);

  const refreshGit = useCallback(async () => {
    if (!params?.sessionId) return;
    const g = await api.repoWorkspaces.gitStatus(params.sessionId);
    setGitInfo(g);
  }, [params?.sessionId]);

  const openFile = useCallback(
    async (path: string) => {
      if (!params?.sessionId) return;
      const f = await api.repoWorkspaces.readFile(params.sessionId, path);
      setActiveFile(f.path);
      setContent(f.content);
    },
    [params?.sessionId],
  );

  useEffect(() => {
    if (!user || !params?.sessionId) return;
    async function init() {
      const sess = await api.repoWorkspaces.get(params.sessionId);
      setTitle(String(sess.title || "Repository Workspace"));
      const fileList = (sess.files as string[]) || [];
      setFiles(fileList);
      const defaultFile =
        fileList.find((p) => p.endsWith(".py") && !p.startsWith("tests/") && !p.endsWith("__init__.py")) ||
        fileList[0];
      if (defaultFile) {
        await openFile(defaultFile);
      }
      await refreshGit();
    }
    init().catch((err) =>
      setError(err instanceof ApiError ? err.message : "Failed to load repo workspace."),
    );
  }, [user, params?.sessionId, openFile, refreshGit]);

  async function handleSaveFile() {
    if (!params?.sessionId || !activeFile || activeFile.startsWith("tests/")) return;
    setSaving(true);
    setError(null);
    try {
      await api.repoWorkspaces.saveFile(params.sessionId, activeFile, content);
      await refreshGit();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to save file.");
    } finally {
      setSaving(false);
    }
  }

  async function handleRunPytest() {
    if (!params?.sessionId) return;
    setRunningTests(true);
    setError(null);
    try {
      if (activeFile && !activeFile.startsWith("tests/")) {
        await api.repoWorkspaces.saveFile(params.sessionId, activeFile, content);
      }
      const res = await api.repoWorkspaces.runTests(params.sessionId);
      setTestResult(res);
      await refreshGit();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to run tests.");
    } finally {
      setRunningTests(false);
    }
  }

  async function handleCommit(e: React.FormEvent) {
    e.preventDefault();
    if (!params?.sessionId || !commitMsg.trim()) return;
    await api.repoWorkspaces.commit(params.sessionId, commitMsg);
    await refreshGit();
  }

  async function handleProposePatch(e: React.FormEvent) {
    e.preventDefault();
    if (!params?.sessionId || !activeFile || !agentPrompt.trim()) return;
    setAgentBusy(true);
    setError(null);
    try {
      const prop = await api.repoWorkspaces.proposeAgentPatch(
        params.sessionId,
        activeFile,
        agentPrompt,
      );
      setAgentAction(prop);
      setAgentPrompt("");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Agent patch proposal failed.");
    } finally {
      setAgentBusy(false);
    }
  }

  async function handleAgentDecision(decision: "ACCEPT" | "REJECT" | "ROLLBACK") {
    if (!params?.sessionId || !agentAction) return;
    const res = await api.repoWorkspaces.decideAgentPatch(
      params.sessionId,
      agentAction.id,
      decision,
    );
    setAgentAction({ ...agentAction, decision: res.decision });
    setContent(res.active_content);
    await refreshGit();
  }

  if (authLoading || !user) return null;

  const prov = gitInfo?.provenance_summary || {};
  const aiRatioPct = Math.round(Number(prov.ai_contribution_ratio || 0) * 100);

  return (
    <div className="h-screen bg-obsidian text-slate-100 flex flex-col overflow-hidden">
      <header className="h-14 shrink-0 border-b border-borderSubtle bg-panel px-4 flex items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <Link
            href="/repo-lab"
            className="flex items-center gap-1.5 text-xs text-slate-400 hover:text-white"
          >
            <ArrowLeft className="h-4 w-4" />
            Repo Labs
          </Link>
          <span className="text-slate-700">|</span>
          <span className="text-sm font-bold text-white">{title}</span>
          {gitInfo && (
            <span className="inline-flex items-center gap-1 text-xs font-mono px-2.5 py-0.5 rounded-full border border-cyan-500/30 bg-cyan-500/10 text-cyan-300">
              <GitBranch className="h-3 w-3" />
              main @ {gitInfo.head_commit}
            </span>
          )}
        </div>

        <div className="flex items-center gap-2.5">
          <span className="text-[11px] font-mono px-2.5 py-1 rounded-lg border border-borderSubtle bg-surface text-slate-300">
            Provenance: {100 - aiRatioPct}% Candidate / {aiRatioPct}% AI Agent
          </span>
          <button
            type="button"
            disabled={saving}
            onClick={() => void handleSaveFile()}
            className="px-3 py-1.5 rounded-lg border border-borderSubtle bg-surface hover:bg-slate-800 text-xs font-medium text-slate-200 flex items-center gap-1.5"
          >
            <Save className="h-3.5 w-3.5 text-indigo-400" />
            {saving ? "Saving..." : "Save File"}
          </button>
          <button
            type="button"
            disabled={runningTests}
            onClick={() => void handleRunPytest()}
            className="px-4 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-xs font-semibold text-white flex items-center gap-1.5"
          >
            {runningTests ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            ) : (
              <Play className="h-3.5 w-3.5" />
            )}
            Run Pytest Suite
          </button>
        </div>
      </header>

      {error && (
        <div className="bg-rose-500/15 border-b border-rose-500/40 px-4 py-2 text-xs text-rose-200">
          {error}
        </div>
      )}

      <div className="flex-1 flex min-h-0">
        {/* Left: File Explorer & Git History */}
        <aside className="w-64 shrink-0 border-r border-borderSubtle bg-panel/80 flex flex-col justify-between p-3 overflow-y-auto">
          <div className="space-y-4">
            <div>
              <div className="text-[11px] uppercase tracking-wider text-slate-400 font-semibold px-2 mb-1.5">
                Repository Files
              </div>
              <div className="space-y-1">
                {files.map((f) => (
                  <button
                    key={f}
                    type="button"
                    onClick={() => void openFile(f)}
                    className={`w-full text-left px-2.5 py-1.5 rounded-lg text-xs font-mono flex items-center gap-2 transition ${
                      activeFile === f
                        ? "bg-indigo-600/20 text-indigo-200 border border-indigo-500/30"
                        : "text-slate-400 hover:bg-surface hover:text-white"
                    }`}
                  >
                    <FileCode className="h-3.5 w-3.5 shrink-0" />
                    <span className="truncate">{f}</span>
                  </button>
                ))}
              </div>
            </div>

            {gitInfo && (
              <div className="border-t border-borderSubtle pt-3 space-y-2">
                <div className="text-[11px] uppercase tracking-wider text-slate-400 font-semibold px-2">
                  Git Commit Log
                </div>
                <div className="space-y-1 text-[11px] font-mono text-slate-300 px-2">
                  {gitInfo.commits.map((c) => (
                    <div key={c} className="truncate" title={c}>
                      • {c}
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>

          <form onSubmit={handleCommit} className="border-t border-borderSubtle pt-3 space-y-2">
            <input
              type="text"
              value={commitMsg}
              onChange={(e) => setCommitMsg(e.target.value)}
              placeholder="Commit message..."
              className="w-full rounded-lg border border-borderSubtle bg-surface px-2.5 py-1.5 text-xs text-white"
            />
            <button
              type="submit"
              className="w-full py-1.5 rounded-lg border border-borderSubtle bg-surface hover:bg-slate-800 text-xs font-medium text-slate-200 flex items-center justify-center gap-1.5"
            >
              <GitCommit className="h-3.5 w-3.5 text-cyan-400" />
              Commit Candidate Changes
            </button>
          </form>
        </aside>

        {/* Center: Monaco Editor + Pytest & Git Diff Console */}
        <section className="flex-1 flex flex-col min-w-0 min-h-0">
          <div className="h-8 border-b border-borderSubtle bg-obsidian/60 px-4 flex items-center text-xs font-mono text-cyan-300">
            {activeFile}
          </div>
          <div className="flex-1 min-h-0">
            <MonacoCodeEditor
              language="python"
              value={content}
              onChange={setContent}
              onShortcutRun={() => void handleRunPytest()}
            />
          </div>

          <div className="h-56 shrink-0 border-t border-borderSubtle bg-panel p-4 overflow-y-auto text-xs space-y-3">
            <div className="flex items-center justify-between">
              <span className="font-semibold text-white">
                Pytest &amp; Working Tree Diff Terminal
              </span>
              {testResult && (
                <span
                  className={`font-mono font-bold ${
                    testResult.verdict === "ACCEPTED"
                      ? "text-emerald-300"
                      : "text-rose-300"
                  }`}
                >
                  {testResult.verdict} ({testResult.passed} passed, {testResult.failed}{" "}
                  failed)
                </span>
              )}
            </div>
            {testResult ? (
              <pre className="rounded-xl bg-obsidian border border-borderSubtle p-3 font-mono text-[11px] text-slate-300 whitespace-pre-wrap">
                {testResult.output}
              </pre>
            ) : (
              <div className="text-slate-500">
                Click &ldquo;Run Pytest Suite&rdquo; to execute the repository unit tests.
              </div>
            )}
            {gitInfo?.unified_diff && (
              <pre className="rounded-xl bg-obsidian border border-borderSubtle p-3 font-mono text-[10px] text-cyan-200 whitespace-pre overflow-x-auto">
                {gitInfo.unified_diff}
              </pre>
            )}
          </div>
        </section>

        {/* Right: Repository Coding Agent (Task Plan + Unified Diff + Approval / Rollback) */}
        <aside className="w-80 lg:w-96 shrink-0 border-l border-borderSubtle bg-panel flex flex-col justify-between">
          <div className="p-4 space-y-3 overflow-y-auto text-xs">
            <div className="flex items-center gap-2 font-semibold text-white border-b border-borderSubtle pb-2.5">
              <Sparkles className="h-4 w-4 text-indigo-400" />
              Repository Task Agent
            </div>

            <div className="rounded-xl border border-borderSubtle bg-surface/60 p-3 text-[11px] text-slate-300 space-y-1">
              <div>
                Candidate lines:{" "}
                <strong className="text-white">
                  {prov.candidate_lines_changed ?? 0}
                </strong>{" "}
                · AI lines:{" "}
                <strong className="text-indigo-300">
                  {prov.agent_lines_changed ?? 0}
                </strong>
              </div>
              <div>
                Accepted patches: {prov.agent_patches_accepted ?? 0} · Rejected:{" "}
                {prov.agent_patches_rejected ?? 0} · Rollbacks:{" "}
                {prov.agent_rollbacks ?? 0}
              </div>
            </div>

            {agentAction && (
              <div className="rounded-xl border border-indigo-500/30 bg-surface p-3.5 space-y-2.5">
                <div className="flex items-center justify-between text-[11px]">
                  <span className="font-mono text-indigo-300">
                    {agentAction.target_file}
                  </span>
                  <span className="font-mono text-slate-400">
                    {agentAction.decision}
                  </span>
                </div>
                <div className="whitespace-pre-wrap text-slate-200">
                  {agentAction.plan_markdown}
                </div>
                <pre className="rounded-lg bg-obsidian border border-borderSubtle p-2 font-mono text-[10px] text-cyan-200 overflow-x-auto whitespace-pre">
                  {agentAction.unified_diff}
                </pre>

                {agentAction.decision === "PENDING" && (
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={() => void handleAgentDecision("ACCEPT")}
                      className="px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-[11px] font-semibold text-white flex items-center gap-1"
                    >
                      <Check className="h-3.5 w-3.5" />
                      Approve &amp; Commit Patch
                    </button>
                    <button
                      type="button"
                      onClick={() => void handleAgentDecision("REJECT")}
                      className="px-3 py-1.5 rounded-lg border border-borderSubtle bg-obsidian text-[11px] text-slate-300 flex items-center gap-1"
                    >
                      <X className="h-3.5 w-3.5" />
                      Reject
                    </button>
                  </div>
                )}

                {agentAction.decision === "ACCEPTED" && (
                  <button
                    type="button"
                    onClick={() => void handleAgentDecision("ROLLBACK")}
                    className="px-3 py-1.5 rounded-lg border border-amber-500/40 bg-amber-500/10 text-[11px] text-amber-200 flex items-center gap-1"
                  >
                    <RotateCcw className="h-3.5 w-3.5" />
                    Rollback AI Commit
                  </button>
                )}
              </div>
            )}
          </div>

          <form
            onSubmit={handleProposePatch}
            className="p-3 border-t border-borderSubtle bg-obsidian/60 space-y-2"
          >
            <textarea
              rows={2}
              value={agentPrompt}
              onChange={(e) => setAgentPrompt(e.target.value)}
              placeholder={`Ask Repo Agent to propose a diff for ${activeFile || "selected file"}...`}
              className="w-full rounded-xl border border-borderSubtle bg-surface px-3 py-2 text-xs text-white"
            />
            <button
              type="submit"
              disabled={agentBusy || !agentPrompt.trim()}
              className="w-full py-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 text-xs font-semibold text-white flex items-center justify-center gap-1.5"
            >
              {agentBusy ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <Sparkles className="h-3.5 w-3.5" />
              )}
              Plan &amp; Propose File Diff
            </button>
          </form>
        </aside>
      </div>
    </div>
  );
}
