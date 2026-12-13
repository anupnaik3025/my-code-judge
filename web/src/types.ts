export type SupportedLanguage = "python" | "javascript" | "java";
export type SubmissionMode = "run" | "submit";

export interface UserPublic {
  id: number;
  username: string;
  email: string;
  solved_count: number;
  score: number;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  user: UserPublic;
}

export interface HealthInfo {
  status: string;
  service: string;
  environment: string;
  execution_backend: string;
  rate_limit_per_minute: number;
  problem_count: number;
}

export interface ProblemSummary {
  id: number;
  slug: string;
  title: string;
  difficulty: string;
  category: string;
  acceptance_rate: number;
  submission_count: number;
  solved_by_me: boolean;
}

export interface ProblemExample {
  input: string;
  output: string;
  explanation: string;
}

export interface ProblemDetail extends ProblemSummary {
  statement: string;
  constraints: string;
  examples: ProblemExample[];
  starter_code: Record<SupportedLanguage, string>;
  time_limit_ms: number;
  memory_limit_mb: number;
}

export interface TestCaseResult {
  index: number;
  is_sample: boolean;
  passed: boolean;
  status: string;
  runtime_ms: number;
  input_preview: string | null;
  expected_preview: string | null;
  actual_preview: string | null;
}

export interface SubmissionResponse {
  id: number;
  problem_slug: string;
  problem_title: string;
  language: SupportedLanguage;
  mode: SubmissionMode;
  status: string;
  passed_count: number;
  total_count: number;
  runtime_ms: number;
  memory_kb: number;
  error_output: string;
  testcase_results: TestCaseResult[];
  created_at: string;
  estimated_complexity: string;
}

export interface LeaderboardEntry {
  rank: number;
  username: string;
  solved_count: number;
  score: number;
}

export interface RoomResponse {
  room_code: string;
  title: string;
  problem_slug: string;
  language: SupportedLanguage;
  code: string;
  updated_at: string;
}
