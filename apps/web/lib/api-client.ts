import { getStoredToken } from "@/lib/auth-storage";
import type {
  AssistantInteractionResponse,
  AuthTokenResponse,
  CandidateIntelligenceResponse,
  CandidateProfileResponse,
  DifficultyLevel,
  ExperienceLevel,
  InterviewerDecisionOutput,
  InterviewResponse,
  InterviewType,
  JobRole,
  QuestionDetail,
  QuestionSummary,
  ReportResponse,
  SubmissionResponse,
  SupportedLanguage,
  TranscriptEntryResponse,
  UserSummary,
  WorkspaceDraftResponse,
} from "@/types/api";

export const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000/api/v1";

export function getWebSocketUrl(interviewId: string, afterSequence = 0): string {
  const token = getStoredToken() || "";
  const wsRoot = API_BASE.replace(/^http/, "ws").replace(/\/api\/v1\/?$/, "");
  return `${wsRoot}/ws/interviews/${interviewId}?token=${encodeURIComponent(token)}&after_sequence=${afterSequence}`;
}

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function apiFetch<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const token = getStoredToken();
  const headers = new Headers(options.headers || {});
  if (!headers.has("Content-Type") && options.body) {
    headers.set("Content-Type", "application/json");
  }
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (!response.ok) {
    let detail = `Request failed (${response.status})`;
    try {
      const payload = await response.json();
      if (typeof payload.detail === "string") {
        detail = payload.detail;
      } else if (Array.isArray(payload.detail)) {
        detail = payload.detail.map((e: { msg?: string }) => e.msg).join(", ");
      }
    } catch {
      // ignore parse errors
    }
    throw new ApiError(response.status, detail);
  }

  if (response.status === 204) {
    return null as T;
  }
  const text = await response.text();
  return (text ? JSON.parse(text) : null) as T;
}

export const api = {
  auth: {
    register(data: {
      email: string;
      password: string;
      full_name: string;
      target_role: JobRole;
      experience_level: ExperienceLevel;
      primary_language: SupportedLanguage;
      account_role?: "candidate" | "recruiter";
    }) {
      return apiFetch<AuthTokenResponse>("/auth/register", {
        method: "POST",
        body: JSON.stringify(data),
      });
    },
    login(data: { email: string; password: string }) {
      return apiFetch<AuthTokenResponse>("/auth/login", {
        method: "POST",
        body: JSON.stringify(data),
      });
    },
    me() {
      return apiFetch<UserSummary>("/auth/me");
    },
  },
  candidates: {
    getProfile() {
      return apiFetch<CandidateProfileResponse>("/candidates/me");
    },
    updateProfile(data: Partial<{
      full_name: string;
      target_role: JobRole;
      experience_level: ExperienceLevel;
      primary_language: SupportedLanguage;
      bio: string;
      skills: { skill: string; proficiency: number }[];
      preferences: {
        preferred_difficulty: DifficultyLevel;
        preferred_duration_minutes: 15 | 30 | 45 | 60;
        preferred_languages: SupportedLanguage[];
      };
    }>) {
      return apiFetch<CandidateProfileResponse>("/candidates/me", {
        method: "PATCH",
        body: JSON.stringify(data),
      });
    },
    getIntelligence() {
      return apiFetch<CandidateIntelligenceResponse>("/candidates/me/intelligence");
    },
    exportData() {
      return apiFetch<Record<string, unknown>>("/candidates/me/export");
    },
    deleteAccount() {
      return apiFetch<void>("/candidates/me", { method: "DELETE" });
    },
  },
  questions: {
    list(params?: { difficulty?: string; topic?: string; interview_type?: string }) {
      const qs = new URLSearchParams();
      if (params?.difficulty) qs.set("difficulty", params.difficulty);
      if (params?.topic) qs.set("topic", params.topic);
      if (params?.interview_type) qs.set("interview_type", params.interview_type);
      const query = qs.toString() ? `?${qs.toString()}` : "";
      return apiFetch<QuestionSummary[]>(`/questions${query}`);
    },
    get(identifier: string) {
      return apiFetch<QuestionDetail>(`/questions/${encodeURIComponent(identifier)}`);
    },
  },
  interviews: {
    create(data: {
      job_role: JobRole;
      experience_level: ExperienceLevel;
      interview_type: InterviewType;
      difficulty: DifficultyLevel;
      programming_language: SupportedLanguage;
      duration_minutes: 15 | 30 | 45 | 60;
      allow_ai_assistant?: boolean;
      enable_voice_mode?: boolean;
      question_slug?: string;
    }) {
      return apiFetch<InterviewResponse>("/interviews", {
        method: "POST",
        body: JSON.stringify(data),
      });
    },
    list() {
      return apiFetch<InterviewResponse[]>("/interviews");
    },
    get(id: string) {
      return apiFetch<InterviewResponse>(`/interviews/${id}`);
    },
    recover(id: string) {
      return apiFetch<{
        interview: InterviewResponse;
        remaining_seconds: number | null;
        active_question_slug: string | null;
        restored_draft_code: string | null;
        restored_language: string;
        last_event_sequence: number;
        event_integrity_valid: boolean;
      }>(`/interviews/${id}/recover`);
    },
    replay(id: string) {
      return apiFetch<Record<string, unknown>>(`/interviews/${id}/replay`);
    },
    start(id: string) {
      return apiFetch<InterviewResponse>(`/interviews/${id}/start`, { method: "POST" });
    },
    pause(id: string) {
      return apiFetch<InterviewResponse>(`/interviews/${id}/pause`, { method: "POST" });
    },
    resume(id: string) {
      return apiFetch<InterviewResponse>(`/interviews/${id}/resume`, { method: "POST" });
    },
    nextQuestion(id: string) {
      return apiFetch<InterviewResponse>(`/interviews/${id}/next-question`, { method: "POST" });
    },
    skipQuestion(id: string) {
      return apiFetch<InterviewResponse>(`/interviews/${id}/skip-question`, { method: "POST" });
    },
    complete(id: string) {
      return apiFetch<InterviewResponse>(`/interviews/${id}/complete`, { method: "POST" });
    },
    updateMediaConsent(
      id: string,
      data: { voice_enabled: boolean; video_enabled: boolean; recording_consent: boolean },
    ) {
      return apiFetch<{
        interview_id: string;
        voice_enabled: boolean;
        video_enabled: boolean;
        recording_consent: boolean;
      }>(`/interviews/${id}/media-consent`, {
        method: "PUT",
        body: JSON.stringify(data),
      });
    },
  },
  interviewer: {
    introduce(interviewId: string) {
      return apiFetch<InterviewerDecisionOutput>(`/interviewer/${interviewId}/introduce`, {
        method: "POST",
      });
    },
    respond(interviewId: string, message: string) {
      return apiFetch<InterviewerDecisionOutput>(`/interviewer/${interviewId}/respond`, {
        method: "POST",
        body: JSON.stringify({ message }),
      });
    },
    probeSubmission(interviewId: string) {
      return apiFetch<InterviewerDecisionOutput>(`/interviewer/${interviewId}/probe-submission`, {
        method: "POST",
      });
    },
  },
  transcripts: {
    list(interviewId: string, params?: { question_id?: string; q?: string }) {
      const qs = new URLSearchParams();
      if (params?.question_id) qs.set("question_id", params.question_id);
      if (params?.q) qs.set("q", params.q);
      const query = qs.toString() ? `?${qs.toString()}` : "";
      return apiFetch<TranscriptEntryResponse[]>(`/transcripts/${interviewId}${query}`);
    },
  },
  assistant: {
    interact(data: {
      question_id: string;
      interview_id?: string | null;
      language: SupportedLanguage;
      mode: "ASK" | "PLAN" | "AGENT";
      prompt: string;
      editor_code: string;
    }) {
      return apiFetch<AssistantInteractionResponse>("/assistant/interact", {
        method: "POST",
        body: JSON.stringify(data),
      });
    },
    decide(interactionId: string, action: "ACCEPT" | "REJECT" | "ROLLBACK") {
      return apiFetch<AssistantInteractionResponse>(
        `/assistant/suggestions/${interactionId}/decide`,
        {
          method: "POST",
          body: JSON.stringify({ action }),
        },
      );
    },
    history(params: { question_id?: string; interview_id?: string }) {
      const qs = new URLSearchParams();
      if (params.question_id) qs.set("question_id", params.question_id);
      if (params.interview_id) qs.set("interview_id", params.interview_id);
      return apiFetch<AssistantInteractionResponse[]>(`/assistant/history?${qs.toString()}`);
    },
  },
  evaluations: {
    evaluate(interviewId: string, recompute = false) {
      return apiFetch<Record<string, unknown>>(
        `/evaluations/${interviewId}/evaluate?recompute=${recompute}`,
        { method: "POST" },
      );
    },
  },
  reports: {
    get(interviewId: string, regenerate = false) {
      return apiFetch<ReportResponse>(
        `/reports/${interviewId}?regenerate=${regenerate}`,
      );
    },
    share(interviewId: string, expiresInHours = 72) {
      return apiFetch<{
        share_token: string;
        interview_id: string;
        expires_at: string;
        candidate_consent: boolean;
      }>(`/reports/${interviewId}/share`, {
        method: "POST",
        body: JSON.stringify({
          candidate_consent: true,
          expires_in_hours: expiresInHours,
        }),
      });
    },
    getShared(shareToken: string) {
      return apiFetch<ReportResponse>(`/reports/shared/${shareToken}`);
    },
    async downloadPdf(interviewId: string) {
      const token = getStoredToken();
      const resp = await fetch(`${API_BASE}/reports/${interviewId}/export.pdf`, {
        headers: token ? { Authorization: `Bearer ${token}` } : {},
      });
      if (!resp.ok) throw new ApiError(resp.status, "Unable to export PDF report.");
      return resp.blob();
    },
  },
  recruiters: {
    createOrganization(data: { name: string; plan_tier: "starter" | "growth" | "enterprise" }) {
      return apiFetch<Record<string, unknown>>("/recruiters/organizations", {
        method: "POST",
        body: JSON.stringify(data),
      });
    },
    listOrganizations() {
      return apiFetch<Array<{ id: string; name: string; slug: string; plan_tier: string; seat_limit: number; monthly_interview_quota: number }>>(
        "/recruiters/organizations",
      );
    },
    getOrgAnalytics(orgId: string) {
      return apiFetch<Record<string, unknown>>(`/recruiters/organizations/${orgId}/analytics`);
    },
    createAssessment(
      orgId: string,
      data: {
        title: string;
        job_role: string;
        interview_type: string;
        difficulty: DifficultyLevel;
        duration_minutes: 15 | 30 | 45 | 60;
      },
    ) {
      return apiFetch<{ id: string; title: string; job_role: string; interview_type: string; difficulty: string }>(
        `/recruiters/organizations/${orgId}/assessments`,
        {
          method: "POST",
          body: JSON.stringify(data),
        },
      );
    },
    inviteCandidate(
      assessmentId: string,
      data: { candidate_email: string; candidate_name: string },
    ) {
      return apiFetch<{
        id: string;
        candidate_email: string;
        candidate_name: string;
        invite_token: string;
        status: string;
      }>(`/recruiters/assessments/${assessmentId}/invitations`, {
        method: "POST",
        body: JSON.stringify(data),
      });
    },
    compareCandidates(assessmentId: string) {
      return apiFetch<{
        assessment_id: string;
        title: string;
        candidates: Array<{
          invitation_id: string;
          candidate_name: string;
          candidate_email: string;
          interview_id: string | null;
          status: string;
          overall_score: number | null;
          confidence: number | null;
        }>;
      }>(`/recruiters/assessments/${assessmentId}/comparison`);
    },
  },
  submissions: {
    getDraft(params: {
      question_id: string;
      language: SupportedLanguage;
      interview_id?: string;
    }) {
      const qs = new URLSearchParams({
        question_id: params.question_id,
        language: params.language,
      });
      if (params.interview_id) qs.set("interview_id", params.interview_id);
      return apiFetch<WorkspaceDraftResponse | null>(`/submissions/draft?${qs.toString()}`);
    },
    saveDraft(data: {
      question_id: string;
      interview_id?: string | null;
      language: SupportedLanguage;
      source_code: string;
    }) {
      return apiFetch<WorkspaceDraftResponse>("/submissions/draft", {
        method: "PUT",
        body: JSON.stringify(data),
      });
    },
    create(data: {
      question_id: string;
      interview_id?: string | null;
      language: SupportedLanguage;
      mode: "run" | "submit";
      source_code: string;
    }) {
      return apiFetch<SubmissionResponse>("/submissions", {
        method: "POST",
        body: JSON.stringify(data),
      });
    },
    list(params?: { question_id?: string; interview_id?: string }) {
      const qs = new URLSearchParams();
      if (params?.question_id) qs.set("question_id", params.question_id);
      if (params?.interview_id) qs.set("interview_id", params.interview_id);
      const query = qs.toString() ? `?${qs.toString()}` : "";
      return apiFetch<SubmissionResponse[]>(`/submissions${query}`);
    },
  },
};
