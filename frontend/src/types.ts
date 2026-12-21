export interface QaUser {
  id: string
  email: string
  name: string
  role: string
  is_active: boolean
}

export interface Environment {
  id: string
  project_id: string
  name: string
  base_url: string
  environment_type: string
  target_nexus_sha?: string | null
  login_email?: string | null
  has_login_credentials: boolean
  observer_email?: string | null
  has_observer_credentials: boolean
  browser_executable_path?: string | null
  headless: boolean
  read_only_validation: boolean
  timeout_seconds: number
  budget_tokens: number
  config: Record<string, any>
  is_default: boolean
  created_at?: string
}

export interface SimulatedUser {
  id: string
  name: string
  user_type: string
  role: string
  description?: string | null
  nexus_email?: string | null
  has_nexus_password: boolean
  permissions: Record<string, any>
  behavior_policy: Record<string, any>
  is_builtin: boolean
}

export interface ScenarioVersion {
  id: string
  scenario_id: string
  version: number
  category: string
  title: string
  description?: string | null
  priority: string
  environment_requirements: Record<string, any>
  simulated_user_id?: string | null
  simulated_user_type?: string | null
  tool_permissions: Record<string, any>
  initial_context: Record<string, any>
  steps: Array<Record<string, any>>
  expected_behavior: string[]
  forbidden_behavior: string[]
  assertions: Array<Record<string, any>>
  evaluations: Array<Record<string, any>>
  evidence_requirements: Record<string, any>
  timeout_seconds: number
  max_tokens: number
  execution_mode: string
  is_golden: boolean
  created_by?: string
  created_at?: string
}

export interface Scenario {
  id: string
  scenario_code: string
  category: string
  title: string
  description?: string | null
  priority: string
  owner?: string | null
  current_version: number
  is_golden: boolean
  version?: ScenarioVersion
  versions?: ScenarioVersion[]
}

export interface TestCaseRun {
  id: string
  run_id: string
  scenario_code: string
  scenario_title: string
  category: string
  scenario_version: number
  execution_mode: string
  status: string
  failure_category?: string | null
  failure_message?: string | null
  trace_id?: string | null
  conversation_id?: string | null
  turn_id?: string | null
  request_id?: string | null
  task_ids: string[]
  execution_ids: string[]
  actual_summary: Record<string, any>
  evaluation_summary: Record<string, any>
  total_tokens?: number | null
  started_at?: string | null
  finished_at?: string | null
  duration_ms?: number | null
}

export interface TestRun {
  id: string
  name: string
  mode: string
  status: string
  execution_mode: string
  target_base_url?: string | null
  target_sha?: string | null
  config: Record<string, any>
  total_cases: number
  passed_cases: number
  failed_cases: number
  blocked_cases: number
  skipped_cases: number
  error_cases: number
  total_tokens: number
  total_duration_ms?: number | null
  cancel_requested: boolean
  error_message?: string | null
  started_at?: string | null
  finished_at?: string | null
  created_at?: string | null
  cases?: TestCaseRun[]
  defects?: Defect[]
}

export interface Defect {
  id: string
  bug_code: string
  title: string
  description?: string | null
  severity: string
  defect_type?: string | null
  status: string
  found_version?: string | null
  affected_module?: string | null
  scenario_code?: string | null
  run_id?: string | null
  case_run_id?: string | null
  trace_id?: string | null
  expected_result?: string | null
  actual_result?: string | null
  evidence_refs: string[]
  owner?: string | null
  fixed_version?: string | null
  fixed_commit?: string | null
  regression_result: Record<string, any>
  first_seen_at?: string | null
  last_seen_at?: string | null
  created_at?: string | null
  updated_at?: string | null
}

export interface EvaluationResult {
  id: string
  check_type: string
  name: string
  status: string
  expected: any
  actual: any
  message?: string | null
  evaluator: string
  evidence_status: string
}

export interface EvidenceArtifact {
  id: string
  kind: string
  name: string
  content_type: string
  size_bytes: number
  sha256?: string | null
  metadata: Record<string, any>
  url: string
  created_at?: string
}
