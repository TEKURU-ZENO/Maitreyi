export type SupportedLanguage = "python" | "javascript" | "java" | "cpp";

export type DifficultyLevel = "Easy" | "Medium" | "Hard";

export type JobRole = "SDE" | "Frontend" | "Backend" | "AI/ML";

export type ExperienceLevel = "Fresher" | "Junior" | "Intermediate";

export type InterviewType = "DSA" | "Technical" | "Mixed";

export type InterviewStatus =
  | "CREATED"
  | "INITIALIZING"
  | "INTERVIEW_ACTIVE"
  | "CODING"
  | "DISCUSSION"
  | "QUESTION_COMPLETED"
  | "EVALUATING"
  | "COMPLETED"
  | "PAUSED"
  | "EXPIRED"
  | "CANCELLED"
  | "FAILED";

export type ExecutionVerdict =
  | "ACCEPTED"
  | "WRONG_ANSWER"
  | "COMPILATION_ERROR"
  | "RUNTIME_ERROR"
  | "TIME_LIMIT_EXCEEDED"
  | "INTERNAL_ERROR";

export interface ComplexityTarget {
  time: string;
  space: string;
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
  expected_complexity: ComplexityTarget;
}

export interface QuestionDetail extends QuestionSummary {
  version: string;
  description_markdown: string;
  constraints: string[];
  starter_code: Record<SupportedLanguage, string>;
  entry_function: string;
  public_test_cases: PublicTestCase[];
}
