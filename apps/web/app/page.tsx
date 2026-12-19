"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  ArrowRight,
  BrainCircuit,
  Code2,
  Cpu,
  FolderGit2,
  Loader2,
  Rocket,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { useAuth } from "@/hooks/use-auth";
import { api, ApiError } from "@/lib/api-client";
import type { LLMRuntimeStatus } from "@/types/api";

export default function LandingPage() {
  const router = useRouter();
  const { setSession } = useAuth();
  const [launchingDemo, setLaunchingDemo] = useState(false);
  const [demoError, setDemoError] = useState<string | null>(null);
  const [llmStatus, setLlmStatus] = useState<LLMRuntimeStatus | null>(null);

  useEffect(() => {
    api.observability.llmStatus().then(setLlmStatus).catch(() => {});
  }, []);

  async function handleOneClickFounderDemo() {
    setDemoError(null);
    setLaunchingDemo(true);
    try {
      const boot = await api.demo.bootstrap();
      setSession({
        access_token: boot.access_token,
        token_type: boot.token_type,
        user: boot.user,
      });
      router.push("/showcase");
    } catch (err) {
      setDemoError(
        err instanceof ApiError
          ? err.message
          : "Start the FastAPI backend on port 8000 to launch the instant Founder Demo.",
      );
    } finally {
      setLaunchingDemo(false);
    }
  }

  return (
    <div className="min-h-screen bg-obsidian text-slate-100 flex flex-col">
      <header className="border-b border-borderSubtle/80 bg-panel/70 backdrop-blur-md">
        <div className="max-w-7xl mx-auto px-6 h-16 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="h-9 w-9 rounded-lg bg-gradient-to-br from-indigo-500 to-cyan-400 flex items-center justify-center font-bold text-slate-950">
              M
            </div>
            <div>
              <span className="font-semibold tracking-wider text-white">MAITREYI</span>
              <span className="ml-2 text-xs uppercase tracking-widest text-indigo-400 border border-indigo-500/30 bg-indigo-500/10 px-2 py-0.5 rounded-full">
                AI Interview Intelligence
              </span>
            </div>
          </div>

          <div className="flex items-center gap-3">
            {llmStatus && (
              <span
                className={`hidden md:inline-flex items-center gap-1.5 text-xs px-3 py-1 rounded-full border ${
                  llmStatus.is_live_neural_llm
                    ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-300"
                    : "border-amber-500/30 bg-amber-500/10 text-amber-300"
                }`}
              >
                <Cpu className="h-3.5 w-3.5" />
                {llmStatus.status_label}
              </span>
            )}
            <Link
              href="/login"
              className="px-4 py-2 text-sm text-slate-300 hover:text-white transition"
            >
              Sign In
            </Link>
            <button
              type="button"
              onClick={() => void handleOneClickFounderDemo()}
              disabled={launchingDemo}
              className="px-4 py-2 text-sm font-semibold rounded-lg bg-gradient-to-r from-indigo-600 to-cyan-600 hover:from-indigo-500 hover:to-cyan-500 text-white transition flex items-center gap-1.5 shadow-lg shadow-indigo-600/20"
            >
              {launchingDemo ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <Rocket className="h-4 w-4" />
              )}
              1-Click Founder Demo
            </button>
          </div>
        </div>
      </header>

      <main className="flex-1 flex flex-col justify-center max-w-6xl mx-auto px-6 py-16">
        <div className="max-w-3xl">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full border border-cyan-500/30 bg-cyan-500/10 text-cyan-300 text-xs font-medium mb-6">
            <Sparkles className="h-3.5 w-3.5" />
            Distinguishing Working Code from Genuine Engineering Understanding
          </div>
          <h1 className="text-4xl sm:text-6xl font-bold tracking-tight text-white leading-tight">
            Beyond answering.{" "}
            <span className="bg-gradient-to-r from-indigo-400 via-cyan-300 to-emerald-300 bg-clip-text text-transparent">
              Demonstrating intelligence.
            </span>
          </h1>
          <p className="mt-6 text-lg text-slate-400 leading-relaxed max-w-2xl">
            MAITREYI measures six distinct dimensions of technical intelligence —
            separating candidates who merely paste working code from engineers who
            steer AI tools critically, debug failures systematically, and defend
            architectural trade-offs under live technical probing.
          </p>

          {demoError && (
            <div className="mt-4 rounded-xl border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-xs text-rose-200">
              {demoError}
            </div>
          )}

          <div className="mt-8 flex flex-wrap items-center gap-4">
            <button
              type="button"
              onClick={() => void handleOneClickFounderDemo()}
              disabled={launchingDemo}
              className="px-6 py-3.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 font-semibold text-white transition flex items-center gap-2 shadow-lg shadow-indigo-600/25"
            >
              {launchingDemo ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <Rocket className="h-4 w-4" />
              )}
              Launch Instant Founder Demo (Zero Setup)
              <ArrowRight className="h-4 w-4" />
            </button>
            <Link
              href="/register"
              className="px-6 py-3.5 rounded-xl border border-borderSubtle bg-panel hover:bg-surface text-slate-200 font-medium transition"
            >
              Create Candidate Account
            </Link>
          </div>
        </div>

        <div className="mt-16 grid grid-cols-1 md:grid-cols-4 gap-5">
          <div className="p-5 rounded-2xl border border-borderSubtle bg-panel/80">
            <div className="h-10 w-10 rounded-xl bg-indigo-500/15 text-indigo-400 flex items-center justify-center mb-4">
              <Code2 className="h-5 w-5" />
            </div>
            <div className="text-xs font-semibold tracking-widest text-indigo-400 uppercase">
              30 Verified Problems
            </div>
            <h3 className="mt-1 text-base font-semibold text-white">
              Deep AI/ML &amp; Systems Bank
            </h3>
            <p className="mt-2 text-xs text-slate-400 leading-relaxed">
              Causal Self-Attention, LoRA PEFT, ECE Calibration, Hybrid RAG RRF,
              Paged KV-Cache, Watermarks, Consistent Hashing, and core DSA.
            </p>
          </div>

          <div className="p-5 rounded-2xl border border-borderSubtle bg-panel/80">
            <div className="h-10 w-10 rounded-xl bg-cyan-500/15 text-cyan-400 flex items-center justify-center mb-4">
              <FolderGit2 className="h-5 w-5" />
            </div>
            <div className="text-xs font-semibold tracking-widest text-cyan-400 uppercase">
              Agentic Git Repo IDE
            </div>
            <h3 className="mt-1 text-base font-semibold text-white">
              Multi-File Repo Tasks
            </h3>
            <p className="mt-2 text-xs text-slate-400 leading-relaxed">
              Isolated Git repositories, multi-file explorer, pytest runner, diff
              approval/rollback, and line-level AI-vs-human contribution tracking.
            </p>
          </div>

          <div className="p-5 rounded-2xl border border-borderSubtle bg-panel/80">
            <div className="h-10 w-10 rounded-xl bg-purple-500/15 text-purple-400 flex items-center justify-center mb-4">
              <BrainCircuit className="h-5 w-5" />
            </div>
            <div className="text-xs font-semibold tracking-widest text-purple-400 uppercase">
              Cloud + Local Qwen/Kimi
            </div>
            <h3 className="mt-1 text-base font-semibold text-white">
              Multi-Tier Live AI Engine
            </h3>
            <p className="mt-2 text-xs text-slate-400 leading-relaxed">
              Supports OpenAI, Gemini, Groq, and Moonshot Kimi, automatically
              falling back to local Qwen/Kimi via Ollama when cloud keys are absent.
            </p>
          </div>

          <div className="p-5 rounded-2xl border border-borderSubtle bg-panel/80">
            <div className="h-10 w-10 rounded-xl bg-emerald-500/15 text-emerald-400 flex items-center justify-center mb-4">
              <ShieldCheck className="h-5 w-5" />
            </div>
            <div className="text-xs font-semibold tracking-widest text-emerald-400 uppercase">
              6-Intelligence Model
            </div>
            <h3 className="mt-1 text-base font-semibold text-white">
              Human-Validated Scoring
            </h3>
            <p className="mt-2 text-xs text-slate-400 leading-relaxed">
              Distinguishes code-only memorizers from AI-fluent architects and
              resilient debuggers, validated against a 3-rater expert benchmark.
            </p>
          </div>
        </div>
      </main>
    </div>
  );
}
