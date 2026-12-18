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
  const [difficulty, setDifficulty] = useState<DifficultyLevel>("Easy");
  const [language, setLanguage] = useState<SupportedLanguage>(defaultLanguage);
  const [duration, setDuration] = useState<15 | 30 | 45>(30);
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
      <div className="w-full max-w-lg rounded-2xl border border-borderSubtle bg-panel p-6 shadow-2xl">
        <div className="flex items-center justify-between border-b border-borderSubtle pb-4">
          <div>
            <h2 className="text-lg font-bold text-white">Configure Technical Interview</h2>
            <p className="text-xs text-slate-400">
              Parameters are saved as an immutable session snapshot upon launch.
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
                <option value="SDE">SDE</option>
                <option value="Backend">Backend</option>
                <option value="Frontend">Frontend</option>
                <option value="AI/ML">AI/ML</option>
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
              </select>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1">
                Interview Type
              </label>
              <select
                value={interviewType}
                onChange={(e) => setInterviewType(e.target.value as InterviewType)}
                className="w-full rounded-xl border border-borderSubtle bg-surface px-3 py-2 text-sm text-white"
              >
                <option value="DSA">DSA</option>
                <option value="Technical">Technical</option>
                <option value="Mixed">Mixed</option>
              </select>
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1">
                Difficulty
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
                onChange={(e) => setDuration(Number(e.target.value) as 15 | 30 | 45)}
                className="w-full rounded-xl border border-borderSubtle bg-surface px-3 py-2 text-sm text-white"
              >
                <option value={15}>15 minutes (1 problem)</option>
                <option value={30}>30 minutes (2 problems)</option>
                <option value={45}>45 minutes (3 problems)</option>
              </select>
            </div>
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
