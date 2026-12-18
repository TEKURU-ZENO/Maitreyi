"use client";

import React, { useState } from "react";
import { useRouter } from "next/navigation";
import { X } from "lucide-react";
import { api, ApiError } from "@/lib/api-client";
import type {
  DifficultyLevel,
  ExperienceLevel,
  InterviewType,
  JobRole,
  SupportedLanguage,
} from "@/types/api";

interface Props {
  open: boolean;
  onClose: () => void;
  defaultRole?: JobRole;
  defaultExperience?: ExperienceLevel;
  defaultLanguage?: SupportedLanguage;
}

const ALL_INTERVIEW_TYPES: InterviewType[] = [
  "DSA",
  "Backend",
  "Frontend",
  "Full-Stack",
  "AI/ML",
  "Data Engineering",
  "Database",
  "System Design",
  "Cloud & DevOps",
  "Cybersecurity",
  "Behavioral",
  "Mixed",
];

const ALL_ROLES: JobRole[] = [
  "SDE",
  "Backend",
  "Frontend",
  "Full-Stack",
  "AI/ML",
  "Data Engineering",
  "DevOps",
  "Cybersecurity",
];

export function InterviewConfigModal({
  open,
  onClose,
  defaultRole = "SDE",
  defaultExperience = "Fresher",
  defaultLanguage = "python",
}: Props) {
  const router = useRouter();
  const [jobRole, setJobRole] = useState<JobRole>(defaultRole);
  const [experience, setExperience] = useState<ExperienceLevel>(defaultExperience);
  const [interviewType, setInterviewType] = useState<InterviewType>("DSA");
  const [difficulty, setDifficulty] = useState<DifficultyLevel>("Medium");
  const [language, setLanguage] = useState<SupportedLanguage>(defaultLanguage);
  const [duration, setDuration] = useState<15 | 30 | 45 | 60>(30);
  const [allowAssistant, setAllowAssistant] = useState(false);
  const [enableVoice, setEnableVoice] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!open) return null;

  async function handleLaunch(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const created = await api.interviews.create({
        job_role: jobRole,
        experience_level: experience,
        interview_type: interviewType,
        difficulty,
        programming_language: language,
        duration_minutes: duration,
        allow_ai_assistant: allowAssistant,
        enable_voice_mode: enableVoice,
      });
      await api.interviews.start(created.id);
      onClose();
      router.push(`/interview/${created.id}`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to initialize interview.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 backdrop-blur-sm p-4">
      <div className="w-full max-w-xl rounded-2xl border border-borderSubtle bg-panel p-6 shadow-2xl">
        <div className="flex items-center justify-between border-b border-borderSubtle pb-4">
          <div>
            <h2 className="text-lg font-bold text-white">Configure Adaptive Technical Interview</h2>
            <p className="text-xs text-slate-400">
              Select from 11 technical tracks; parameters lock into an immutable session snapshot.
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-surface hover:text-white"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {error && (
          <div className="mt-4 rounded-xl border border-rose-500/40 bg-rose-500/10 px-3.5 py-2.5 text-xs text-rose-300">
            {error}
          </div>
        )}

        <form onSubmit={handleLaunch} className="mt-5 space-y-4">
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1">
                Job Role
              </label>
              <select
                value={jobRole}
                onChange={(e) => setJobRole(e.target.value as JobRole)}
                className="w-full rounded-xl border border-borderSubtle bg-surface px-3 py-2 text-sm text-white"
              >
                {ALL_ROLES.map((r) => (
                  <option key={r} value={r}>
                    {r}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1">
                Experience Level
              </label>
              <select
                value={experience}
                onChange={(e) => setExperience(e.target.value as ExperienceLevel)}
                className="w-full rounded-xl border border-borderSubtle bg-surface px-3 py-2 text-sm text-white"
              >
                <option value="Fresher">Fresher</option>
                <option value="Junior">Junior</option>
                <option value="Intermediate">Intermediate</option>
                <option value="Senior">Senior</option>
              </select>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1">
                Interview Track
              </label>
              <select
                value={interviewType}
                onChange={(e) => setInterviewType(e.target.value as InterviewType)}
                className="w-full rounded-xl border border-borderSubtle bg-surface px-3 py-2 text-sm text-white"
              >
                {ALL_INTERVIEW_TYPES.map((t) => (
                  <option key={t} value={t}>
                    {t}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1">
                Difficulty Calibration
              </label>
              <select
                value={difficulty}
                onChange={(e) => setDifficulty(e.target.value as DifficultyLevel)}
                className="w-full rounded-xl border border-borderSubtle bg-surface px-3 py-2 text-sm text-white"
              >
                <option value="Easy">Easy</option>
                <option value="Medium">Medium</option>
                <option value="Hard">Hard</option>
              </select>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1">
                Programming Language
              </label>
              <select
                value={language}
                onChange={(e) => setLanguage(e.target.value as SupportedLanguage)}
                className="w-full rounded-xl border border-borderSubtle bg-surface px-3 py-2 text-sm text-white"
              >
                <option value="python">Python</option>
                <option value="javascript">JavaScript</option>
                <option value="java">Java</option>
                <option value="cpp">C++</option>
              </select>
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1">
                Duration
              </label>
              <select
                value={duration}
                onChange={(e) => setDuration(Number(e.target.value) as 15 | 30 | 45 | 60)}
                className="w-full rounded-xl border border-borderSubtle bg-surface px-3 py-2 text-sm text-white"
              >
                <option value={15}>15 minutes (1 problem)</option>
                <option value={30}>30 minutes (2 problems)</option>
                <option value={45}>45 minutes (3 problems)</option>
                <option value={60}>60 minutes (4 problems)</option>
              </select>
            </div>
          </div>

          <div className="rounded-xl border border-borderSubtle bg-surface/60 p-3.5 space-y-2.5 text-xs">
            <label className="flex items-center justify-between gap-3 cursor-pointer">
              <div>
                <span className="font-semibold text-white">
                  Enable Controlled AI Coding Assistant (ASK / PLAN / AGENT)
                </span>
                <p className="text-[11px] text-slate-400">
                  Provenance is tracked transparently in your final evaluation report.
                </p>
              </div>
              <input
                type="checkbox"
                checked={allowAssistant}
                onChange={(e) => setAllowAssistant(e.target.checked)}
                className="h-4 w-4 accent-indigo-500"
              />
            </label>

            <label className="flex items-center justify-between gap-3 cursor-pointer border-t border-borderSubtle pt-2.5">
              <div>
                <span className="font-semibold text-white">
                  Enable Voice Interviewer (STT + TTS)
                </span>
                <p className="text-[11px] text-slate-400">
                  Speak explanations via browser microphone and hear MAITREYI follow-ups aloud.
                </p>
              </div>
              <input
                type="checkbox"
                checked={enableVoice}
                onChange={(e) => setEnableVoice(e.target.checked)}
                className="h-4 w-4 accent-cyan-500"
              />
            </label>
          </div>

          <div className="flex justify-end gap-3 pt-3 border-t border-borderSubtle">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 rounded-xl border border-borderSubtle text-sm text-slate-300 hover:bg-surface"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={loading}
              className="px-5 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 disabled:opacity-60 text-sm font-semibold text-white transition"
            >
              {loading ? "Initializing..." : "Launch Interview Room"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
