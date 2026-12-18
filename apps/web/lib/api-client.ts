import { getStoredToken } from "@/lib/auth-storage";
import type {
  AuthTokenResponse,
  CandidateProfileResponse,
  DifficultyLevel,
  ExperienceLevel,
  InterviewResponse,
  InterviewType,
  JobRole,
  QuestionDetail,
  QuestionSummary,
  SubmissionResponse,
  SupportedLanguage,
  UserSummary,
  WorkspaceDraftResponse,
} from "@/types/api";

const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000/api/v1";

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
        preferred_duration_minutes: 15 | 30 | 45;
        preferred_languages: SupportedLanguage[];
      };
    }>) {
      return apiFetch<CandidateProfileResponse>("/candidates/me", {
        method: "PATCH",
        body: JSON.stringify(data),
      });
    },
  },
  questions: {
    list() {
      return apiFetch<QuestionSummary[]>("/questions");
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
      duration_minutes: 15 | 30 | 45;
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
    start(id: string) {
      return apiFetch<InterviewResponse>(`/interviews/${id}/start`, {
        method: "POST",
      });
    },
    complete(id: string) {
      return apiFetch<InterviewResponse>(`/interviews/${id}/complete`, {
        method: "POST",
      });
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
