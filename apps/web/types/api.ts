export type SupportedLanguage = "python" | "javascript" | "java" | "cpp";
export type JobRole = "SDE" | "Frontend" | "Backend" | "AI/ML";
export type ExperienceLevel = "Fresher" | "Junior" | "Intermediate";
export type DifficultyLevel = "Easy" | "Medium" | "Hard";
export type InterviewType = "DSA" | "Technical" | "Mixed";

export interface UserSummary {
  id: string;
  email: string;
  full_name: string;
  target_role: JobRole;
  experience_level: ExperienceLevel;
  primary_language: SupportedLanguage;
  created_at: string;
}

export interface AuthTokenResponse {
  access_token: string;
  token_type: string;
  user: UserSummary;
}

export interface CandidateDashboardStats {
  total_interviews: number;
  completed_interviews: number;
  total_submissions: number;
  accepted_submissions: number;
  acceptance_rate: number;
  solved_questions_count: number;
}

export interface SkillItem {
  skill: string;
  proficiency: number;
}

export interface CandidateProfileResponse {
  user_id: string;
  email: string;
  full_name: string;
  target_role: JobRole;
  experience_level: ExperienceLevel;
  primary_language: SupportedLanguage;
  bio: string | null;
  skills: SkillItem[];
  preferences: {
    preferred_difficulty: DifficultyLevel;
    preferred_duration_minutes: 15 | 30 | 45;
    preferred_languages: SupportedLanguage[];
  };
  stats: CandidateDashboardStats;
}

export interface PublicTestCase {
  id: string;
  ordinal: number;
  input_data: Record<string, unknown>;
  expected_output: unknown;
  explanation?: string | null;
}

export interface QuestionSummary {
  id: string;
  code: string;
  slug: string;
  title: string;
  topic: string;
  difficulty: DifficultyLevel;
  skills: string[];
  supported_languages: SupportedLanguage[];
  expected_complexity: {
    time: string;
    space: string;
  };
}

export interface QuestionDetail extends QuestionSummary {
  version: string;
  description_markdown: string;
  constraints: string[];
  starter_code: Record<string, string>;
  entry_function: string;
  parameter_order: string[];
  public_test_cases: PublicTestCase[];
}

export interface InterviewQuestionItem {
  id: string;
  ordinal: number;
  question_id: string;
  question_code: string;
  question_slug: string;
  question_title: string;
  difficulty: DifficultyLevel;
  topic: string;
  status: string;
}

export interface InterviewResponse {
  id: string;
  user_id: string;
  status: string;
  config_snapshot: {
    job_role: JobRole;
    experience_level: ExperienceLevel;
    interview_type: InterviewType;
    difficulty: DifficultyLevel;
    programming_language: SupportedLanguage;
    duration_minutes: 15 | 30 | 45;
    mapped_skills: string[];
    question_count: number;
  };
  duration_minutes: number;
  active_question_index: number;
  started_at: string | null;
  expires_at: string | null;
  completed_at: string | null;
  created_at: string;
  questions: InterviewQuestionItem[];
}

export interface TestCaseExecutionDetail {
  ordinal: number;
  visibility: "public" | "hidden";
  passed: boolean;
  runtime_ms: number;
  input_data: Record<string, unknown> | null;
  expected_output: unknown;
  actual_output: unknown;
  error: string | null;
  redacted: boolean;
}

export interface ExecutionResultResponse {
  id: string;
  submission_id: string;
  provider: string;
  verdict: string;
  passed_count: number;
  total_count: number;
  public_passed_count: number;
  public_total_count: number;
  hidden_passed_count: number;
  hidden_total_count: number;
  runtime_ms: number;
  memory_kb: number | null;
  stdout: string | null;
  stderr: string | null;
  compile_output: string | null;
  test_case_results: TestCaseExecutionDetail[];
  created_at: string;
}

export interface SubmissionResponse {
  id: string;
  user_id: string;
  interview_id: string | null;
  question_id: string;
  question_version_id: string;
  version_number: number;
  mode: "run" | "submit";
  language: SupportedLanguage;
  source_code: string;
  code_sha256: string;
  status: string;
  created_at: string;
  execution_result: ExecutionResultResponse | null;
}

export interface WorkspaceDraftResponse {
  question_id: string;
  interview_id: string | null;
  language: SupportedLanguage;
  source_code: string;
  updated_at: string;
}
