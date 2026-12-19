"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Rocket } from "lucide-react";
import { api, ApiError } from "@/lib/api-client";
import { useAuth } from "@/hooks/use-auth";
import { roleHome } from "@/lib/roles";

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
      router.push(roleHome(auth.user.role));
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
      <div className="w-full max-w-md glass rounded-3xl p-8 animate-fade-up">
        <div className="flex items-center gap-3 mb-7">
          <div className="h-10 w-10 rounded-xl bg-gold-sheen flex items-center justify-center font-display text-lg font-semibold text-ink shadow-gold-sm">
            M
          </div>
          <div>
            <div className="font-display text-lg font-semibold tracking-tight text-ivory">
              Maitreyi
            </div>
            <div className="text-[11px] text-ivory/45">Candidate &amp; founder access</div>
          </div>
        </div>

        <button
          type="button"
          onClick={() => void handleInstantFounderDemo()}
          disabled={submitting}
          className="w-full mb-5 rounded-xl bg-gold-sheen hover:shadow-gold active:scale-[0.99] py-3 px-4 text-xs font-semibold text-ink transition-all duration-300 flex items-center justify-center gap-2 disabled:opacity-60"
        >
          <Rocket className="h-4 w-4" />
          One-click instant founder demo (seeded + live AI)
        </button>

        <div className="my-5 flex items-center gap-3">
          <span className="h-px flex-1 bg-borderSubtle" />
          <span className="shrink-0 whitespace-nowrap text-[10px] tracking-[0.18em] text-ivory/35 uppercase">
            or sign in
          </span>
          <span className="h-px flex-1 bg-borderSubtle" />
        </div>

        {error && (
          <div
            role="alert"
            className="mt-3 rounded-xl border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-sm text-rose-300"
          >
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="mt-4 space-y-4">
          <div>
            <label className="block text-[11px] font-medium tracking-wide text-ivory/60 mb-1.5">
              Email address
            </label>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="founder.demo@maitreyi.ai"
              className="w-full rounded-xl border border-borderSubtle bg-obsidian/60 px-3.5 py-2.5 text-sm text-ivory placeholder-ivory/25 transition-colors focus:border-indigo-500/60 focus:outline-none"
            />
          </div>

          <div>
            <label className="block text-[11px] font-medium tracking-wide text-ivory/60 mb-1.5">
              Password
            </label>
            <input
              type="password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••"
              className="w-full rounded-xl border border-borderSubtle bg-obsidian/60 px-3.5 py-2.5 text-sm text-ivory placeholder-ivory/25 transition-colors focus:border-indigo-500/60 focus:outline-none"
            />
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="w-full rounded-xl border border-indigo-500/25 bg-indigo-500/10 hover:bg-indigo-500/15 hover:border-indigo-500/40 disabled:opacity-60 py-2.5 text-sm font-semibold text-indigo-100 transition-all duration-300"
          >
            {submitting ? "Signing in…" : "Sign in with email"}
          </button>
        </form>

        <p className="mt-6 text-center text-sm text-ivory/45">
          New to Maitreyi?{" "}
          <Link href="/register" className="text-indigo-300 hover:text-indigo-200 font-medium">
            Create an account
          </Link>
        </p>
      </div>
    </div>
  );
}
