export type SupportedLanguage = "python" | "javascript" | "java" | "cpp";
export type JobRole =
  | "SDE"
  | "Frontend"
  | "Backend"
  | "Full-Stack"
  | "AI/ML"
  | "Data Engineering"
  | "DevOps"
  | "Cybersecurity";
export type ExperienceLevel = "Fresher" | "Junior" | "Intermediate" | "Senior";
export type DifficultyLevel = "Easy" | "Medium" | "Hard";
export type InterviewType =
  | "DSA"
  | "Technical"
  | "Mixed"
  | "Backend"
  | "Frontend"
  | "Full-Stack"
  | "AI/ML"
  | "Data Engineering"
  | "Database"
  | "System Design"
  | "Cloud & DevOps"
  | "Cybersecurity"
  | "Behavioral";

export interface UserSummary {
  id: string;
  email: string;
  full_name: string;
  role: string;
  email_verified: boolean;
  target_role: JobRole;
  experience_level: ExperienceLevel;
  primary_language: SupportedLanguage;
  created_at: string;
}

export interface AuthTokenResponse {
  access_token: string;
  refresh_token?: string | null;
  verification_token_preview?: string | null;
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
    preferred_duration_minutes: 15 | 30 | 45 | 60;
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
  interview_types?: string[];
  skills: string[];
  supported_languages: SupportedLanguage[];
  expected_complexity: {
    time: string;
    space: string;
  };
  quality_score?: number;
}

export interface QuestionDetail extends QuestionSummary {
  version: string;
  description_markdown: string;
  constraints: string[];
  starter_code: Record<string, string>;
  entry_function: string;
  parameter_order: string[];
  source_attribution?: string;
  license_spdx?: string;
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
  allocated_seconds?: number;
  time_spent_seconds?: number;
  attempts_count?: number;
  skipped?: boolean;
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
    duration_minutes: 15 | 30 | 45 | 60;
    allow_ai_assistant?: boolean;
    enable_voice_mode?: boolean;
    mapped_skills: string[];
    question_count: number;
  };
  duration_minutes: number;
  active_question_index: number;
  remaining_seconds?: number | null;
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

export interface TranscriptEntryResponse {
  id: string;
  interview_id: string;
  question_id: string | null;
  submission_id: string | null;
  execution_result_id: string | null;
  event_id: string | null;
  sequence: number;
  speaker: "interviewer" | "candidate" | "system";
  probe_intent: string | null;
  content: string;
  content_hash: string;
  metadata_json: Record<string, unknown>;
  created_at: string;
}

export interface InterviewerDecisionOutput {
  intent: string;
  message: string;
  difficulty: string;
  reasoning_target: string;
  recommended_action: string;
  approved_action: string;
  interview_status: string;
  active_question_index: number;
  evidence_references: string[];
}

export interface AssistantInteractionResponse {
  id: string;
  question_id: string;
  interview_id: string | null;
  language: string;
  mode: "ASK" | "PLAN" | "AGENT";
  user_prompt: string;
  assistant_response: string;
  proposed_code: string | null;
  diff_unified: string | null;
  decision: string;
  active_editor_code?: string | null;
  created_at: string;
}

export interface IntelligenceDimensionEvidence {
  status: "OBSERVED" | "INFERRED" | "NOT_OBSERVED";
  score: number | null;
  confidence: number;
  uncertainty_band: number | null;
  what_was_observed: string[];
  supporting_sources: string[];
  what_was_inferred: string[];
  evidence_that_would_change_score: string;
}

export interface AIAttributionMetadata {
  provider?: string;
  model_name?: string;
  tier?: string;
  is_live_neural_llm?: boolean;
  is_fallback?: boolean;
  failover_occurred?: boolean;
  prompt_version?: string;
  latency_ms?: number;
}

export interface ReportPayload {
  interview_id: string;
  generated_at: string;
  methodology_disclosure: string;
  summary: {
    overall_score: number;
    deterministic_score: number;
    reasoning_score: number;
    communication_score: number;
    time_management_score: number;
    confidence: number;
    assisted_ratio: number;
    candidate_archetype?: string;
    is_overridden: boolean;
    job_role: string;
    experience_level: string;
    interview_type: string;
    difficulty: string;
    programming_language: string;
  };
  dimension_scores: Record<string, number>;
  intelligence_dimensions?: Record<string, number | null>;
  intelligence_evidence?: Record<string, IntelligenceDimensionEvidence>;
  deterministic_metrics?: Record<string, unknown>;
  model_judgments?: Record<string, unknown>;
  ai_attribution?: AIAttributionMetadata;
  rubric_weights: Record<string, number>;
  skill_breakdown: Record<string, number>;
  integrity_summary?: {
    policy_disclosure: string;
    scoring_impact_weight?: number;
    signal_counts: Record<string, number>;
    signals_by_trust_level?: {
      UNVERIFIED_CLIENT_TELEMETRY: number;
      SERVER_AUTHORITATIVE: number;
    };
    total_signals: number;
    submission_versions_count: number;
    provenance_breakdown: {
      trust_level?: string;
      independent_submissions: number;
      ai_assisted_submissions: number;
    };
    reviewer_context_notes: string[];
  };
  question_breakdown: Array<{
    question_id: string;
    code: string;
    slug: string;
    title: string;
    topic: string;
    difficulty: string;
    status: string;
    skipped: boolean;
    attempts_count: number;
    time_spent_seconds: number;
    verdict: string;
    passed_count: number;
    total_count: number;
    runtime_ms: number;
    question_score: number;
  }>;
  strengths: string[];
  weaknesses: string[];
  recommendations: string[];
  missing_evidence: string[];
  contradictory_evidence: string[];
  evidence_references: Array<{
    id: string;
    dimension: string;
    evidence_type: string;
    evidence_ref_id: string;
    quote: string | null;
    rationale: string;
  }>;
}

export interface ReportResponse {
  id: string;
  interview_id: string;
  report_version: string;
  integrity_sha256: string;
  payload: ReportPayload;
  created_at: string;
}

export interface CandidateIntelligenceResponse {
  user_id: string;
  average_overall_score: number;
  longitudinal_improvement_delta: number;
  evaluated_interviews_count: number;
  total_submissions_count: number;
  solved_questions_count: number;
  score_timeline: Array<{
    interview_id: string;
    date: string;
    interview_type: string;
    difficulty: string;
    overall_score: number;
    confidence: number;
  }>;
  dimension_averages: Record<string, number>;
  repeated_weaknesses: Array<{ dimension: string; occurrences: number }>;
  skill_proficiencies: Array<{
    skill: string;
    category: string;
    proficiency_score: number;
    confidence: number;
    evidence_count: number;
  }>;
  skill_gaps: string[];
  recommended_practice: Array<{
    code: string;
    slug: string;
    title: string;
    topic: string;
    difficulty: string;
    reason: string;
    priority: number;
  }>;
}

export interface LLMRuntimeStatus {
  tier: "cloud" | "local_llm" | "heuristic";
  provider: string;
  active_model: string;
  secondary_model: string | null;
  base_url: string;
  is_live_neural_llm: boolean;
  is_fallback: boolean;
  status_label: string;
  available_local_models: string[];
}
