"use client";

import React, { useEffect, useState } from "react";
import { Building2, Plus, Send, Users } from "lucide-react";
import { SidebarNav } from "@/components/dashboard/sidebar-nav";
import { useAuth } from "@/hooks/use-auth";
import { useRoleGuard } from "@/hooks/use-role-guard";
import { RECRUITER_ROLES } from "@/lib/roles";
import { api, ApiError } from "@/lib/api-client";
import type { DifficultyLevel } from "@/types/api";

export default function RecruiterPlatformPage() {
  const { refreshUser } = useAuth();
  const { user, loading, authorized } = useRoleGuard(RECRUITER_ROLES);
  const [orgs, setOrgs] = useState<
    Array<{ id: string; name: string; slug: string; plan_tier: string; seat_limit: number; monthly_interview_quota: number }>
  >([]);
  const [orgName, setOrgName] = useState("");
  const [selectedOrgId, setSelectedOrgId] = useState<string>("");
  const [assessmentTitle, setAssessmentTitle] = useState("Backend & Systems Technical Screen");
  const [assessmentTrack, setAssessmentTrack] = useState("Backend");
  const [assessmentDiff, setAssessmentDiff] = useState<DifficultyLevel>("Medium");
  const [activeAssessmentId, setActiveAssessmentId] = useState<string>("");
  const [inviteEmail, setInviteEmail] = useState("");
  const [inviteName, setInviteName] = useState("");
  const [issuedInviteToken, setIssuedInviteToken] = useState<string | null>(null);
  const [comparison, setComparison] = useState<
    Array<{
      invitation_id: string;
      candidate_name: string;
      candidate_email: string;
      status: string;
      overall_score: number | null;
      confidence: number | null;
    }>
  >([]);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);

  useEffect(() => {
    if (!user) return;
    api.recruiters
      .listOrganizations()
      .then((items) => {
        setOrgs(items);
        if (items[0]) setSelectedOrgId(items[0].id);
      })
      .catch(() => {});
  }, [user]);

  async function handleCreateOrg(e: React.FormEvent) {
    e.preventDefault();
    if (!orgName.trim()) return;
    try {
      await api.recruiters.createOrganization({
        name: orgName,
        plan_tier: "growth",
      });
      await refreshUser();
      const updated = await api.recruiters.listOrganizations();
      setOrgs(updated);
      if (updated[0]) setSelectedOrgId(updated[0].id);
      setOrgName("");
      setStatusMsg("Organization initialized and recruiter privileges activated.");
    } catch (err) {
      setStatusMsg(err instanceof ApiError ? err.message : "Failed to create organization.");
    }
  }

  async function handleCreateAssessment(e: React.FormEvent) {
    e.preventDefault();
    if (!selectedOrgId) return;
    try {
      const created = await api.recruiters.createAssessment(selectedOrgId, {
        title: assessmentTitle,
        job_role: "Backend",
        interview_type: assessmentTrack,
        difficulty: assessmentDiff,
        duration_minutes: 30,
      });
      setActiveAssessmentId(created.id);
      setStatusMsg(`Created assessment campaign: ${created.title}`);
    } catch (err) {
      setStatusMsg(err instanceof ApiError ? err.message : "Failed to create assessment.");
    }
  }

  async function handleInviteCandidate(e: React.FormEvent) {
    e.preventDefault();
    if (!activeAssessmentId) return;
    try {
      const inv = await api.recruiters.inviteCandidate(activeAssessmentId, {
        candidate_email: inviteEmail,
        candidate_name: inviteName,
      });
      setIssuedInviteToken(inv.invite_token);
      const comp = await api.recruiters.compareCandidates(activeAssessmentId);
      setComparison(comp.candidates);
      setInviteEmail("");
      setInviteName("");
    } catch (err) {
      setStatusMsg(err instanceof ApiError ? err.message : "Failed to send invitation.");
    }
  }

  if (loading || !authorized || !user) return null;

  return (
    <div className="min-h-screen bg-obsidian flex">
      <SidebarNav />
      <main className="flex-1 p-8 overflow-y-auto">
        <div className="max-w-5xl mx-auto space-y-6">
          <div className="animate-fade-up">
            <div className="text-[11px] uppercase tracking-[0.2em] text-indigo-300/80 font-medium">
              Interviewer console
            </div>
            <div className="mt-2 h-px w-10 rule-gold" />
            <h1 className="mt-3 font-display text-3xl font-semibold tracking-tight text-ivory">
              Recruiter &amp; reviewer workspace
            </h1>
            <p className="mt-2 text-sm text-ivory/50 max-w-2xl">
              Manage isolated hiring organizations, role-calibrated assessment campaigns, candidate invitations, blind reviewer assignments, and audit exports.
            </p>
          </div>

          {user.email.toLowerCase() === "founder.demo@maitreyi.ai" && (
            <div className="rounded-xl border border-amber-500/40 bg-amber-500/10 px-4 py-3 text-xs text-amber-200">
              <strong>Tenant Isolation Active:</strong> The shared Founder Demo token (`scope=demo_sandbox`) is intentionally isolated from creating or accessing multi-tenant recruiter organizations. Register a standard recruiter account to test organization RBAC and audit exports.
            </div>
          )}

          {statusMsg && (
            <div className="rounded-xl border border-indigo-500/40 bg-indigo-500/10 px-4 py-3 text-xs text-indigo-200">
              {statusMsg}
            </div>
          )}

          <section className="rounded-2xl border border-borderSubtle bg-panel p-6 space-y-4">
            <h2 className="text-base font-semibold text-white flex items-center gap-2">
              <Building2 className="h-4 w-4 text-indigo-400" />
              1. Organization Workspace
            </h2>
            <form onSubmit={handleCreateOrg} className="flex flex-wrap gap-3">
              <input
                type="text"
                value={orgName}
                onChange={(e) => setOrgName(e.target.value)}
                placeholder="Acme Engineering Org"
                className="flex-1 min-w-[220px] rounded-xl border border-borderSubtle bg-surface px-3.5 py-2 text-sm text-white"
              />
              <button
                type="submit"
                className="px-4 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-xs font-semibold text-white flex items-center gap-1.5"
              >
                <Plus className="h-3.5 w-3.5" />
                Create Organization
              </button>
            </form>

            {orgs.length > 0 && (
              <div className="flex flex-wrap gap-2 pt-2">
                {orgs.map((o) => (
                  <button
                    key={o.id}
                    type="button"
                    onClick={() => setSelectedOrgId(o.id)}
                    className={`px-3.5 py-2 rounded-xl border text-xs font-medium transition ${
                      selectedOrgId === o.id
                        ? "border-indigo-500 bg-indigo-500/20 text-white"
                        : "border-borderSubtle bg-surface text-slate-400"
                    }`}
                  >
                    {o.name} ({o.plan_tier} · {o.monthly_interview_quota} quota/mo)
                  </button>
                ))}
              </div>
            )}
          </section>

          {selectedOrgId && (
            <section className="rounded-2xl border border-borderSubtle bg-panel p-6 space-y-4">
              <h2 className="text-base font-semibold text-white">
                2. Create Role-Calibrated Assessment Campaign
              </h2>
              <form
                onSubmit={handleCreateAssessment}
                className="grid grid-cols-1 md:grid-cols-4 gap-3"
              >
                <input
                  type="text"
                  value={assessmentTitle}
                  onChange={(e) => setAssessmentTitle(e.target.value)}
                  className="md:col-span-2 rounded-xl border border-borderSubtle bg-surface px-3.5 py-2 text-sm text-white"
                />
                <select
                  value={assessmentTrack}
                  onChange={(e) => setAssessmentTrack(e.target.value)}
                  className="rounded-xl border border-borderSubtle bg-surface px-3 py-2 text-sm text-white"
                >
                  <option value="DSA">DSA</option>
                  <option value="Backend">Backend</option>
                  <option value="System Design">System Design</option>
                  <option value="AI/ML">AI/ML</option>
                  <option value="Cybersecurity">Cybersecurity</option>
                </select>
                <select
                  value={assessmentDiff}
                  onChange={(e) =>
                    setAssessmentDiff(e.target.value as DifficultyLevel)
                  }
                  className="rounded-xl border border-borderSubtle bg-surface px-3 py-2 text-sm text-white"
                >
                  <option value="Easy">Easy</option>
                  <option value="Medium">Medium</option>
                  <option value="Hard">Hard</option>
                </select>
                <div className="md:col-span-4">
                  <button
                    type="submit"
                    className="px-4 py-2 rounded-xl bg-cyan-600 hover:bg-cyan-500 text-xs font-semibold text-slate-950"
                  >
                    Save Assessment Campaign
                  </button>
                </div>
              </form>
            </section>
          )}

          {activeAssessmentId && (
            <section className="rounded-2xl border border-borderSubtle bg-panel p-6 space-y-4">
              <h2 className="text-base font-semibold text-white flex items-center gap-2">
                <Users className="h-4 w-4 text-cyan-400" />
                3. Invite Candidates &amp; Compare Rubric Scores
              </h2>
              <form
                onSubmit={handleInviteCandidate}
                className="grid grid-cols-1 md:grid-cols-3 gap-3"
              >
                <input
                  type="text"
                  required
                  value={inviteName}
                  onChange={(e) => setInviteName(e.target.value)}
                  placeholder="Candidate Name"
                  className="rounded-xl border border-borderSubtle bg-surface px-3.5 py-2 text-sm text-white"
                />
                <input
                  type="email"
                  required
                  value={inviteEmail}
                  onChange={(e) => setInviteEmail(e.target.value)}
                  placeholder="candidate@company.com"
                  className="rounded-xl border border-borderSubtle bg-surface px-3.5 py-2 text-sm text-white"
                />
                <button
                  type="submit"
                  className="px-4 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-xs font-semibold text-white flex items-center justify-center gap-1.5"
                >
                  <Send className="h-3.5 w-3.5" />
                  Issue Invite Token
                </button>
              </form>

              {issuedInviteToken && (
                <div className="rounded-xl border border-emerald-500/30 bg-emerald-500/10 p-3 text-xs text-emerald-200 font-mono">
                  Invite Token Issued: {issuedInviteToken}
                </div>
              )}

              {comparison.length > 0 && (
                <div className="divide-y divide-borderSubtle pt-2 text-xs">
                  {comparison.map((c) => (
                    <div
                      key={c.invitation_id}
                      className="py-2.5 flex items-center justify-between"
                    >
                      <div>
                        <span className="font-semibold text-white">
                          {c.candidate_name}
                        </span>{" "}
                        <span className="text-slate-400">({c.candidate_email})</span>
                      </div>
                      <div className="font-mono text-cyan-300">
                        {c.status} ·{" "}
                        {c.overall_score !== null
                          ? `${c.overall_score}/100`
                          : "Pending Evaluation"}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </section>
          )}
        </div>
      </main>
    </div>
  );
}
