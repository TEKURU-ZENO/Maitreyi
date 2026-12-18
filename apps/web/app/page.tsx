import Link from "next/link";
import { ArrowRight, BrainCircuit, Code2, ShieldCheck, Sparkles } from "lucide-react";

export default function LandingPage() {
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
                AI Interview
              </span>
            </div>
          </div>
          <div className="flex items-center gap-3">
            <Link
              href="/login"
              className="px-4 py-2 text-sm text-slate-300 hover:text-white transition"
            >
              Sign In
            </Link>
            <Link
              href="/register"
              className="px-4 py-2 text-sm font-medium rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white transition flex items-center gap-1.5"
            >
              Start Practicing
              <ArrowRight className="h-4 w-4" />
            </Link>
          </div>
        </div>
      </header>

      <main className="flex-1 flex flex-col justify-center max-w-6xl mx-auto px-6 py-20">
        <div className="max-w-3xl">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full border border-cyan-500/30 bg-cyan-500/10 text-cyan-300 text-xs font-medium mb-6">
            <Sparkles className="h-3.5 w-3.5" />
            Adaptive Technical Interview Intelligence
          </div>
          <h1 className="text-4xl sm:text-6xl font-bold tracking-tight text-white leading-tight">
            Beyond answering.{" "}
            <span className="bg-gradient-to-r from-indigo-400 via-cyan-300 to-emerald-300 bg-clip-text text-transparent">
              Demonstrating intelligence.
            </span>
          </h1>
          <p className="mt-6 text-lg text-slate-400 leading-relaxed max-w-2xl">
            MAITREYI evaluates not only what you know, but how you think, solve,
            explain, and adapt — pairing a verified DSA coding workspace and
            deterministic execution engine with structured technical interviewing.
          </p>
          <div className="mt-8 flex flex-wrap items-center gap-4">
            <Link
              href="/register"
              className="px-6 py-3 rounded-xl bg-indigo-600 hover:bg-indigo-500 font-medium text-white transition flex items-center gap-2 shadow-lg shadow-indigo-600/20"
            >
              Create Candidate Account
              <ArrowRight className="h-4 w-4" />
            </Link>
            <Link
              href="/dashboard"
              className="px-6 py-3 rounded-xl border border-borderSubtle bg-panel hover:bg-surface text-slate-200 font-medium transition"
            >
              Open Dashboard
            </Link>
          </div>
        </div>

        <div className="mt-16 grid grid-cols-1 md:grid-cols-3 gap-6">
          <div className="p-6 rounded-2xl border border-borderSubtle bg-panel/80">
            <div className="h-10 w-10 rounded-xl bg-indigo-500/15 text-indigo-400 flex items-center justify-center mb-4">
              <Code2 className="h-5 w-5" />
            </div>
            <div className="text-xs font-semibold tracking-widest text-indigo-400 uppercase">
              01 · Code
            </div>
            <h3 className="mt-1 text-lg font-semibold text-white">
              Execution Intelligence
            </h3>
            <p className="mt-2 text-sm text-slate-400">
              Monaco coding workspace with auto-saved drafts, immutable versioned
              submissions, and isolated public + hidden test execution.
            </p>
          </div>

          <div className="p-6 rounded-2xl border border-borderSubtle bg-panel/80">
            <div className="h-10 w-10 rounded-xl bg-cyan-500/15 text-cyan-400 flex items-center justify-center mb-4">
              <BrainCircuit className="h-5 w-5" />
            </div>
            <div className="text-xs font-semibold tracking-widest text-cyan-400 uppercase">
              02 · Reason
            </div>
            <h3 className="mt-1 text-lg font-semibold text-white">
              Interview Intelligence
            </h3>
            <p className="mt-2 text-sm text-slate-400">
              Server-authoritative interview sessions designed to probe algorithmic
              complexity, data-structure trade-offs, and edge cases.
            </p>
          </div>

          <div className="p-6 rounded-2xl border border-borderSubtle bg-panel/80">
            <div className="h-10 w-10 rounded-xl bg-emerald-500/15 text-emerald-400 flex items-center justify-center mb-4">
              <ShieldCheck className="h-5 w-5" />
            </div>
            <div className="text-xs font-semibold tracking-widest text-emerald-400 uppercase">
              03 · Evaluate
            </div>
            <h3 className="mt-1 text-lg font-semibold text-white">
              Evaluation Intelligence
            </h3>
            <p className="mt-2 text-sm text-slate-400">
              Reproducible, rubric-aligned assessments anchored directly to
              verified execution results and candidate explanations.
            </p>
          </div>
        </div>
      </main>
    </div>
  );
}
