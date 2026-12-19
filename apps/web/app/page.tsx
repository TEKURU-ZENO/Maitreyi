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

  const features = [
    {
      index: "01",
      icon: Code2,
      eyebrow: "30 verified problems",
      title: "Deep AI/ML & systems bank",
      body: "Causal self-attention, LoRA PEFT, ECE calibration, hybrid RAG RRF, paged KV-cache, watermarks, consistent hashing, and core DSA.",
    },
    {
      index: "02",
      icon: FolderGit2,
      eyebrow: "Agentic Git repo IDE",
      title: "Multi-file repo tasks",
      body: "Isolated Git repositories, a multi-file explorer, a pytest runner, diff approval and rollback, and line-level AI-vs-human attribution.",
    },
    {
      index: "03",
      icon: BrainCircuit,
      eyebrow: "Cloud + local Qwen / Kimi",
      title: "Multi-tier live AI engine",
      body: "Runs on OpenAI, Gemini, Groq, and Moonshot Kimi, and falls back to local Qwen or Kimi through Ollama when no cloud key is present.",
    },
    {
      index: "04",
      icon: ShieldCheck,
      eyebrow: "6-intelligence model",
      title: "Human-validated scoring",
      body: "Separates code-only memorizers from AI-fluent architects and resilient debuggers, validated against a three-rater expert panel.",
    },
  ];

  return (
    <div className="min-h-screen bg-obsidian text-ivory flex flex-col">
      <header className="sticky top-0 z-20 glass">
        <div className="max-w-7xl mx-auto px-6 h-[4.5rem] flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="h-10 w-10 rounded-xl bg-gold-sheen flex items-center justify-center font-display text-xl font-semibold text-ink shadow-gold-sm">
              M
            </div>
            <div className="flex items-baseline gap-2.5">
              <span className="font-display text-lg font-semibold tracking-tight text-ivory">
                Maitreyi
              </span>
              <span className="hidden sm:inline text-[10px] uppercase tracking-[0.22em] text-indigo-300/80">
                Interview Intelligence
              </span>
            </div>
          </div>

          <div className="flex items-center gap-3">
            {llmStatus && (
              <span
                className={`hidden md:inline-flex items-center gap-1.5 text-xs px-3 py-1.5 rounded-full border ${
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
              className="px-4 py-2 text-sm text-ivory/70 hover:text-ivory transition-colors"
            >
              Sign in
            </Link>
            <button
              type="button"
              onClick={() => void handleOneClickFounderDemo()}
              disabled={launchingDemo}
              className="group px-4 py-2 text-sm font-semibold rounded-xl bg-gold-sheen text-ink transition-all duration-300 hover:shadow-gold active:scale-[0.98] flex items-center gap-1.5 disabled:opacity-60"
            >
              {launchingDemo ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <Rocket className="h-4 w-4" />
              )}
              Founder demo
            </button>
          </div>
        </div>
      </header>

      <main className="flex-1 flex flex-col justify-center max-w-6xl w-full mx-auto px-6 py-20 md:py-24">
        <div className="max-w-3xl animate-fade-up">
          <div className="inline-flex items-center gap-2.5 text-xs text-indigo-200/80 mb-7">
            <Sparkles className="h-3.5 w-3.5 text-indigo-400" />
            <span className="tracking-wide">
              Telling working code apart from genuine engineering understanding
            </span>
          </div>
          <h1 className="font-display text-5xl sm:text-7xl font-semibold tracking-tightest leading-[1.02] text-ivory">
            Beyond answering.
            <span className="block italic text-gold">
              Demonstrating intelligence.
            </span>
          </h1>
          <p className="mt-7 text-lg text-ivory/55 leading-relaxed max-w-[60ch]">
            Maitreyi measures six distinct dimensions of technical intelligence —
            separating candidates who paste working code from engineers who steer
            AI tools critically, debug failures methodically, and defend
            architectural trade-offs under live probing.
          </p>

          {demoError && (
            <div
              role="alert"
              className="mt-5 rounded-xl border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-xs text-rose-200"
            >
              {demoError}
            </div>
          )}

          <div className="mt-9 flex flex-wrap items-center gap-4">
            <button
              type="button"
              onClick={() => void handleOneClickFounderDemo()}
              disabled={launchingDemo}
              className="group px-6 py-3.5 rounded-2xl bg-gold-sheen text-ink font-semibold transition-all duration-300 hover:shadow-gold active:scale-[0.98] flex items-center gap-2 disabled:opacity-60"
            >
              {launchingDemo ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <Rocket className="h-4 w-4" />
              )}
              Launch the instant founder demo
              <ArrowRight className="h-4 w-4 transition-transform duration-300 group-hover:translate-x-0.5" />
            </button>
            <Link
              href="/register"
              className="px-6 py-3.5 rounded-2xl border border-borderSubtle bg-surface/40 hover:border-indigo-500/40 hover:bg-surface text-ivory/90 font-medium transition-all duration-300"
            >
              Create a candidate account
            </Link>
          </div>
        </div>

        <div className="mt-20 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-px rounded-3xl overflow-hidden border border-borderSubtle bg-borderSubtle/60">
          {features.map((f, i) => {
            const Icon = f.icon;
            return (
              <article
                key={f.index}
                className="group relative bg-panel/90 p-6 transition-colors duration-300 hover:bg-surface/70 animate-fade-up"
                style={{ animationDelay: `${0.12 + i * 0.08}s` }}
              >
                <span className="absolute right-5 top-5 font-mono text-[11px] tabular-nums text-ivory/25">
                  {f.index}
                </span>
                <div className="h-11 w-11 rounded-xl border border-indigo-500/25 bg-indigo-500/10 text-indigo-300 flex items-center justify-center mb-5 transition-all duration-300 group-hover:border-indigo-500/50 group-hover:shadow-gold-sm">
                  <Icon className="h-5 w-5" />
                </div>
                <div className="text-[11px] font-medium tracking-[0.14em] uppercase text-indigo-300/80">
                  {f.eyebrow}
                </div>
                <h3 className="mt-2 font-display text-lg font-medium text-ivory">
                  {f.title}
                </h3>
                <p className="mt-2.5 text-[13px] text-ivory/50 leading-relaxed">
                  {f.body}
                </p>
              </article>
            );
          })}
        </div>
      </main>
    </div>
  );
}
