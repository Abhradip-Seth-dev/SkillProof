export type Difficulty = 'EASY' | 'MEDIUM' | 'HARD';

export type ExecutionMode =
  | 'FUNCTION_LEVEL'
  | 'REPOSITORY_LEVEL'
  | 'ENVIRONMENT_LEVEL';

export interface ChallengeExample {
  input_data: string;
  expected_output: string;
  sequence: number;
}

export type SubmissionStatus =
  | 'QUEUED'
  | 'PROCESSING'
  | 'COMPLETED'
  | 'SYSTEM_ERROR';

export type SubmissionVerdict =
  | 'PASSED'
  | 'WRONG_ANSWER'
  | 'COMPILE_ERROR'
  | 'RUNTIME_ERROR'
  | 'TIME_LIMIT_EXCEEDED';

export type SubmissionResultStatus = 'PASSED' | 'FAILED' | 'ERROR';

export interface RecentSubmissionItem {
  id: string;
  challenge_id: string;
  challenge_title: string;
  challenge_slug: string;
  language: string;
  status: SubmissionStatus;
  verdict: SubmissionVerdict | null;
  score: number;
  passed_tests: number;
  total_tests: number;
  submitted_at: string;
  completed_at: string | null;
}

export interface DeveloperDashboardResponse {
  total_challenges_attempted: number;
  solved_challenges: number;
  total_submissions: number;
  overall_test_pass_rate: number;
  skills_demonstrated: string[];
  recent_submissions: RecentSubmissionItem[];
}

export interface Challenge {
  id: string;
  title: string;
  slug: string;
  description: string;
  difficulty: Difficulty;
  category: string | null;
  execution_mode: ExecutionMode;
  estimated_time_minutes: number | null;
  required_execution_environment: string | null;
  starter_structure: string[] | null;
  evaluation_rubric: Record<string, number> | null;
  sample_data_and_config: Record<string, unknown> | null;
  constraints: string | null;
  input_format: string | null;
  output_format: string | null;
  explanation: string | null;
  is_published: boolean;
  time_limit: number | null;
  memory_limit: number | null;
  skills: string[];
  examples: ChallengeExample[];
}

export interface ChallengeListResponse {
  items: Challenge[];
  page: number;
  limit: number;
  total: number;
}

export interface SubmissionCreatePayload {
  challenge_id: string;
  language: string;
  source_code: string;
}

export interface SubmissionCreateResponse {
  id: string;
  challenge_id: string;
  status: SubmissionStatus;
}

export interface SubmissionSummary {
  id: string;
  challenge_id: string;
  language: string;
  status: SubmissionStatus;
  verdict: SubmissionVerdict | null;
  total_tests: number;
  passed_tests: number;
  score: number;
  execution_time: number | null;
  memory_used: number | null;
  submitted_at: string;
  completed_at: string | null;
}

export interface SubmissionListResponse {
  items: SubmissionSummary[];
  page: number;
  limit: number;
  total: number;
}

export interface SubmissionDetail extends SubmissionSummary {
  source_code: string;
}

export interface SubmissionStatusResponse {
  id: string;
  status: SubmissionStatus;
  verdict: SubmissionVerdict | null;
  total_tests: number;
  passed_tests: number;
  score: number;
  execution_time: number | null;
  memory_used: number | null;
  submitted_at: string;
  completed_at: string | null;
}

export interface SubmissionResult {
  id: string;
  test_case_id: string;
  is_hidden: boolean;
  status: SubmissionResultStatus;
  actual_output: string | null;
  execution_time: number | null;
  memory_used: number | null;
  error_message: string | null;
  created_at: string;
}

export interface EvidenceReport {
  id: number;
  submission_id: string;
  user_id: string;
  challenge_id: string;
  passed_test_cases: number;
  total_test_cases: number;
  execution_time: number | null;
  memory_used: number | null;
  skills_demonstrated: string[];
  weakness_indicators: string[];
  assessment_summary: string | null;
  created_at: string;
}

export type TrendType =
  | 'improving'
  | 'declining'
  | 'stable'
  | 'insufficient_data';

export interface SkillAnalyticsItem {
  skill_name: string;
  challenges_attempted: number;
  challenges_solved: number;
  test_case_pass_rate: number | null;
  average_execution_time: number | null;
  average_memory_used: number | null;
  recent_trend: TrendType;
  last_demonstrated_at: string | null;
  has_sufficient_data: boolean;
}

export interface SkillAnalyticsResponse {
  skills: SkillAnalyticsItem[];
}

export type WorkspaceStatus =
  | 'PROVISIONING'
  | 'READY'
  | 'ACTIVE'
  | 'SNAPSHOTTING'
  | 'EXPIRED'
  | 'DESTROYED'
  | 'FAILED';

export interface WorkspaceResponse {
  id: string;
  challenge_id: string;
  template_id: string;
  status: WorkspaceStatus;
  cpu_limit: number;
  memory_limit_mb: number;
  pids_limit: number;
  last_activity_at: string;
  expires_at: string;
  created_at: string;
}

export interface FileEntry {
  name: string;
  path: string;
  is_dir: boolean;
  size_bytes: number | null;
}

export interface FileListResponse {
  workspace_id: string;
  entries: FileEntry[];
}

export interface FileContentResponse {
  path: string;
  content: string;
}
