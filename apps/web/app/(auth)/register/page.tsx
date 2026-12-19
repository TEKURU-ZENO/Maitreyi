"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { GraduationCap, Building2 } from "lucide-react";
import { api, ApiError } from "@/lib/api-client";
import { useAuth } from "@/hooks/use-auth";
import { roleHome } from "@/lib/roles";
import type { ExperienceLevel, JobRole, SupportedLanguage } from "@/types/api";

export default function RegisterPage() {
  const router = useRouter();
  const { setSession } = useAuth();
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [targetRole, setTargetRole] = useState<JobRole>("SDE");
  const [experienceLevel, setExperienceLevel] = useState<ExperienceLevel>("Fresher");
  const [primaryLanguage, setPrimaryLanguage] = useState<SupportedLanguage>("python");
  const [accountRole, setAccountRole] = useState<"candidate" | "recruiter">("candidate");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const isRecruiter = accountRole === "recruiter";

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const auth = await api.auth.register({
        full_name: fullName,
        email,
        password,
        target_role: targetRole,
        experience_level: experienceLevel,
        primary_language: primaryLanguage,
        account_role: accountRole,
      });
      setSession(auth);
      router.push(roleHome(auth.user.role));
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : "Registration failed. Verify the FastAPI server is running on port 8000.",
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="min-h-screen bg-obsidian flex items-center justify-center px-4 py-10">
      <div className="w-full max-w-lg glass rounded-3xl p-8 animate-fade-up">
        <div className="flex items-center gap-3 mb-6">
          <div className="h-10 w-10 rounded-xl bg-gold-sheen flex items-center justify-center font-display text-lg font-semibold text-ink shadow-gold-sm">
            M
          </div>
          <div>
            <div className="font-display text-lg font-semibold tracking-tight text-ivory">
              Maitreyi
            </div>
            <div className="text-[11px] text-ivory/45">Candidate onboarding</div>
          </div>
        </div>

        <h1 className="font-display text-2xl font-semibold tracking-tight text-ivory">
          {isRecruiter ? "Create your hiring account" : "Create your candidate profile"}
        </h1>
        <p className="mt-1.5 text-sm text-ivory/50">
          {isRecruiter
            ? "Set up an organization, build assessments, and review candidate scorecards."
            : "Configure your baseline role, experience level, and primary language."}
        </p>

        <div className="mt-5 grid grid-cols-2 gap-3">
          {(
            [
              {
                value: "candidate" as const,
                icon: GraduationCap,
                title: "I'm a candidate",
                desc: "Take interviews & practice",
              },
              {
                value: "recruiter" as const,
                icon: Building2,
                title: "I'm an interviewer",
                desc: "Assess & review candidates",
              },
            ]
          ).map((opt) => {
            const Icon = opt.icon;
            const selected = accountRole === opt.value;
            return (
              <button
                key={opt.value}
                type="button"
                onClick={() => setAccountRole(opt.value)}
                aria-pressed={selected}
                className={`rounded-2xl border p-4 text-left transition-all duration-200 ${
                  selected
                    ? "border-indigo-500/50 bg-indigo-500/10 shadow-gold-sm"
                    : "border-borderSubtle bg-obsidian/40 hover:border-indigo-500/30 hover:bg-surface/50"
                }`}
              >
                <Icon
                  className={`h-5 w-5 ${selected ? "text-indigo-300" : "text-ivory/40"}`}
                />
                <div className="mt-2.5 text-sm font-semibold text-ivory">
                  {opt.title}
                </div>
                <div className="text-[11px] text-ivory/45">{opt.desc}</div>
              </button>
            );
          })}
        </div>

        {error && (
          <div className="mt-4 rounded-xl border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-sm text-rose-300">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="mt-6 space-y-4">
          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1.5">
              Full Name
            </label>
            <input
              type="text"
              required
              minLength={2}
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              placeholder="Aarav Sharma"
              className="w-full rounded-xl border border-borderSubtle bg-obsidian/60 px-3.5 py-2.5 text-sm text-ivory placeholder-ivory/25 transition-colors focus:border-indigo-500/60 focus:outline-none"
            />
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1.5">
                Email Address
              </label>
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="candidate@example.com"
                className="w-full rounded-xl border border-borderSubtle bg-obsidian/60 px-3.5 py-2.5 text-sm text-ivory placeholder-ivory/25 transition-colors focus:border-indigo-500/60 focus:outline-none"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1.5">
                Password (min 8 chars)
              </label>
              <input
                type="password"
                required
                minLength={8}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••••••"
                className="w-full rounded-xl border border-borderSubtle bg-obsidian/60 px-3.5 py-2.5 text-sm text-ivory placeholder-ivory/25 transition-colors focus:border-indigo-500/60 focus:outline-none"
              />
            </div>
          </div>

          {!isRecruiter && (
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1.5">
                Target Role
              </label>
              <select
                value={targetRole}
                onChange={(e) => setTargetRole(e.target.value as JobRole)}
                className="w-full rounded-xl border border-borderSubtle bg-obsidian/60 px-3 py-2.5 text-sm text-ivory transition-colors focus:border-indigo-500/60 focus:outline-none"
              >
                <option value="SDE">SDE</option>
                <option value="Backend">Backend</option>
                <option value="Frontend">Frontend</option>
                <option value="AI/ML">AI/ML</option>
              </select>
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1.5">
                Experience
              </label>
              <select
                value={experienceLevel}
                onChange={(e) => setExperienceLevel(e.target.value as ExperienceLevel)}
                className="w-full rounded-xl border border-borderSubtle bg-obsidian/60 px-3 py-2.5 text-sm text-ivory transition-colors focus:border-indigo-500/60 focus:outline-none"
              >
                <option value="Fresher">Fresher</option>
                <option value="Junior">Junior</option>
                <option value="Intermediate">Intermediate</option>
              </select>
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1.5">
                Language
              </label>
              <select
                value={primaryLanguage}
                onChange={(e) => setPrimaryLanguage(e.target.value as SupportedLanguage)}
                className="w-full rounded-xl border border-borderSubtle bg-obsidian/60 px-3 py-2.5 text-sm text-ivory transition-colors focus:border-indigo-500/60 focus:outline-none"
              >
                <option value="python">Python</option>
                <option value="javascript">JavaScript</option>
                <option value="java">Java</option>
                <option value="cpp">C++</option>
              </select>
            </div>
          </div>
          )}

          <button
            type="submit"
            disabled={submitting}
            className="w-full rounded-xl bg-gold-sheen text-ink hover:shadow-gold active:scale-[0.99] disabled:opacity-60 py-3 text-sm font-semibold transition-all duration-300"
          >
            {submitting
              ? "Creating account…"
              : isRecruiter
                ? "Create hiring account & continue"
                : "Create account & enter workspace"}
          </button>
        </form>

        <p className="mt-6 text-center text-sm text-ivory/45">
          Already registered?{" "}
          <Link href="/login" className="text-indigo-300 hover:text-indigo-200 font-medium">
            Sign in
          </Link>
        </p>
      </div>
    </div>
  );
}
