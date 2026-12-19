"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Rocket } from "lucide-react";
import { api, ApiError } from "@/lib/api-client";
import { useAuth } from "@/hooks/use-auth";

export default function LoginPage() {
  const router = useRouter();
  const { setSession } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const auth = await api.auth.login({ email, password });
      setSession(auth);
      router.push("/dashboard");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Unable to sign in. Verify API is running.");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleInstantFounderDemo() {
    setError(null);
    setSubmitting(true);
    try {
      const boot = await api.demo.bootstrap();
      setSession({
        access_token: boot.access_token,
        token_type: boot.token_type,
        user: boot.user,
      });
      router.push("/showcase");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to initialize Founder Demo.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="min-h-screen bg-obsidian flex items-center justify-center px-4">
      <div className="w-full max-w-md rounded-2xl border border-borderSubtle bg-panel p-8 shadow-2xl">
        <div className="flex items-center gap-3 mb-6">
          <div className="h-9 w-9 rounded-lg bg-gradient-to-br from-indigo-500 to-cyan-400 flex items-center justify-center font-bold text-slate-950">
            M
          </div>
          <div>
            <div className="font-semibold tracking-wider text-white">MAITREYI</div>
            <div className="text-xs text-slate-400">Candidate &amp; Founder Access</div>
          </div>
        </div>

        <button
          type="button"
          onClick={() => void handleInstantFounderDemo()}
          disabled={submitting}
          className="w-full mb-5 rounded-xl bg-gradient-to-r from-indigo-600 to-cyan-600 hover:from-indigo-500 hover:to-cyan-500 py-2.5 px-4 text-xs font-semibold text-white transition flex items-center justify-center gap-2 shadow-lg shadow-indigo-600/20"
        >
          <Rocket className="h-4 w-4" />
          1-Click Instant Founder Demo (Seeded Sessions + Live AI)
        </button>

        <div className="relative my-4 flex items-center justify-center">
          <span className="border-t border-borderSubtle w-full" />
          <span className="bg-panel px-3 text-[11px] text-slate-500 uppercase">or sign in</span>
          <span className="border-t border-borderSubtle w-full" />
        </div>

        {error && (
          <div className="mt-3 rounded-xl border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-sm text-rose-300">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="mt-4 space-y-4">
          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1.5">
              Email Address
            </label>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="founder.demo@maitreyi.ai"
              className="w-full rounded-xl border border-borderSubtle bg-surface px-3.5 py-2.5 text-sm text-white placeholder-slate-500 focus:border-indigo-500 focus:outline-none"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1.5">
              Password
            </label>
            <input
              type="password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••"
              className="w-full rounded-xl border border-borderSubtle bg-surface px-3.5 py-2.5 text-sm text-white placeholder-slate-500 focus:border-indigo-500 focus:outline-none"
            />
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="w-full rounded-xl border border-borderSubtle bg-surface hover:bg-slate-800 disabled:opacity-60 py-2.5 text-sm font-semibold text-white transition"
          >
            {submitting ? "Signing in..." : "Sign In with Email"}
          </button>
        </form>

        <p className="mt-6 text-center text-sm text-slate-400">
          New to MAITREYI?{" "}
          <Link href="/register" className="text-indigo-400 hover:text-indigo-300 font-medium">
            Create an account
          </Link>
        </p>
      </div>
    </div>
  );
}
