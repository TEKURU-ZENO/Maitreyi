"use client";

import React, { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { Download, Trash2 } from "lucide-react";
import { SidebarNav } from "@/components/dashboard/sidebar-nav";
import { useAuth } from "@/hooks/use-auth";
import { api, ApiError } from "@/lib/api-client";
import type { ExperienceLevel, JobRole, SupportedLanguage } from "@/types/api";

export default function SettingsPage() {
  const router = useRouter();
  const { user, loading: authLoading, refreshUser, logout } = useAuth();
  const [fullName, setFullName] = useState("");
  const [targetRole, setTargetRole] = useState<JobRole>("SDE");
  const [experienceLevel, setExperienceLevel] = useState<ExperienceLevel>("Fresher");
  const [primaryLanguage, setPrimaryLanguage] = useState<SupportedLanguage>("python");
  const [bio, setBio] = useState("");
  const [skillsInput, setSkillsInput] = useState("");
  const [saving, setSaving] = useState(false);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);

  useEffect(() => {
    if (!authLoading && !user) {
      router.replace("/login");
    }
  }, [authLoading, user, router]);

  useEffect(() => {
    if (!user) return;
    api.candidates.getProfile().then((prof) => {
      setFullName(prof.full_name);
      setTargetRole(prof.target_role);
      setExperienceLevel(prof.experience_level);
      setPrimaryLanguage(prof.primary_language);
      setBio(prof.bio || "");
      setSkillsInput(prof.skills.map((s) => s.skill).join(", "));
    });
  }, [user]);

  async function handleSave(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    setStatusMsg(null);
    try {
      const skills = skillsInput
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean)
        .map((skill) => ({ skill, proficiency: 3 }));
      await api.candidates.updateProfile({
        full_name: fullName,
        target_role: targetRole,
        experience_level: experienceLevel,
        primary_language: primaryLanguage,
        bio,
        skills,
      });
      await refreshUser();
      setStatusMsg("Profile updated.");
    } catch (err) {
      setStatusMsg(err instanceof ApiError ? err.message : "Failed to save profile.");
    } finally {
      setSaving(false);
    }
  }

  async function handleExportMyData() {
    const bundle = await api.candidates.exportData();
    const blob = new Blob([JSON.stringify(bundle, null, 2)], {
      type: "application/json",
    });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "maitreyi-candidate-data-export.json";
    a.click();
    URL.revokeObjectURL(url);
  }

  async function handleDeleteMyAccount() {
    if (
      !window.confirm(
        "Permanently delete your MAITREYI account, profile, submissions, and interview history?",
      )
    ) {
      return;
    }
    await api.candidates.deleteAccount();
    logout();
  }

  if (authLoading || !user) return null;

  return (
    <div className="min-h-screen bg-obsidian flex">
      <SidebarNav />
      <main className="flex-1 p-8 overflow-y-auto">
        <div className="max-w-2xl mx-auto space-y-6">
          <div className="rounded-2xl border border-borderSubtle bg-panel p-6">
            <h1 className="text-xl font-bold text-white">
              Candidate Profile &amp; Preferences
            </h1>
            <p className="mt-1 text-xs text-slate-400">
              Customize your default interview configuration and tracked technical skills.
            </p>

            {statusMsg && (
              <div className="mt-4 rounded-xl border border-indigo-500/40 bg-indigo-500/10 px-4 py-2.5 text-xs text-indigo-200">
                {statusMsg}
              </div>
            )}

            <form onSubmit={handleSave} className="mt-6 space-y-4">
              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1">
                  Full Name
                </label>
                <input
                  type="text"
                  required
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  className="w-full rounded-xl border border-borderSubtle bg-surface px-3.5 py-2 text-sm text-white"
                />
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                <div>
                  <label className="block text-xs font-medium text-slate-300 mb-1">
                    Target Role
                  </label>
                  <select
                    value={targetRole}
                    onChange={(e) => setTargetRole(e.target.value as JobRole)}
                    className="w-full rounded-xl border border-borderSubtle bg-surface px-3 py-2 text-sm text-white"
                  >
                    <option value="SDE">SDE</option>
                    <option value="Backend">Backend</option>
                    <option value="Frontend">Frontend</option>
                    <option value="Full-Stack">Full-Stack</option>
                    <option value="AI/ML">AI/ML</option>
                    <option value="Data Engineering">Data Engineering</option>
                    <option value="DevOps">DevOps</option>
                    <option value="Cybersecurity">Cybersecurity</option>
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-300 mb-1">
                    Experience
                  </label>
                  <select
                    value={experienceLevel}
                    onChange={(e) =>
                      setExperienceLevel(e.target.value as ExperienceLevel)
                    }
                    className="w-full rounded-xl border border-borderSubtle bg-surface px-3 py-2 text-sm text-white"
                  >
                    <option value="Fresher">Fresher</option>
                    <option value="Junior">Junior</option>
                    <option value="Intermediate">Intermediate</option>
                    <option value="Senior">Senior</option>
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-300 mb-1">
                    Primary Language
                  </label>
                  <select
                    value={primaryLanguage}
                    onChange={(e) =>
                      setPrimaryLanguage(e.target.value as SupportedLanguage)
                    }
                    className="w-full rounded-xl border border-borderSubtle bg-surface px-3 py-2 text-sm text-white"
                  >
                    <option value="python">Python</option>
                    <option value="javascript">JavaScript</option>
                    <option value="java">Java</option>
                    <option value="cpp">C++</option>
                  </select>
                </div>
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1">
                  Skills (comma-separated)
                </label>
                <input
                  type="text"
                  value={skillsInput}
                  onChange={(e) => setSkillsInput(e.target.value)}
                  placeholder="Arrays, Hash Maps, Dynamic Programming, System Design"
                  className="w-full rounded-xl border border-borderSubtle bg-surface px-3.5 py-2 text-sm text-white"
                />
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1">
                  Engineering Bio / Goals
                </label>
                <textarea
                  rows={3}
                  value={bio}
                  onChange={(e) => setBio(e.target.value)}
                  className="w-full rounded-xl border border-borderSubtle bg-surface px-3.5 py-2 text-sm text-white"
                />
              </div>

              <button
                type="submit"
                disabled={saving}
                className="px-5 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 disabled:opacity-60 text-sm font-semibold text-white transition"
              >
                {saving ? "Saving..." : "Save Profile"}
              </button>
            </form>
          </div>

          {/* Privacy, Portable Export & Account Deletion (Phases 8.3 & 11.4) */}
          <div className="rounded-2xl border border-borderSubtle bg-panel p-6 space-y-4">
            <h2 className="text-base font-semibold text-white">
              Privacy, Data Portability &amp; Retention Controls
            </h2>
            <p className="text-xs text-slate-400">
              Export your complete competency profile, submissions, and analytics in portable JSON, or permanently delete your account.
            </p>
            <div className="flex flex-wrap gap-3">
              <button
                type="button"
                onClick={() => void handleExportMyData()}
                className="px-4 py-2 rounded-xl border border-borderSubtle bg-surface hover:bg-slate-800 text-xs font-semibold text-slate-200 flex items-center gap-1.5"
              >
                <Download className="h-3.5 w-3.5 text-cyan-400" />
                Export My Data (JSON)
              </button>
              <button
                type="button"
                onClick={() => void handleDeleteMyAccount()}
                className="px-4 py-2 rounded-xl border border-rose-500/40 bg-rose-500/10 hover:bg-rose-500/20 text-xs font-semibold text-rose-300 flex items-center gap-1.5"
              >
                <Trash2 className="h-3.5 w-3.5" />
                Delete Account Permanently
              </button>
            </div>
          </div>
        </div>
      </main>
    </div>
  );
}
