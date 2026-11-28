export type Status = 'pending' | 'running' | 'done' | 'failed' | 'wait'
export type Scenario = 'success' | 'recoverable_failure' | 'failed' | 'rejected_patch'
export type Mode = 'idle' | 'live' | 'demo'
export type WsStatus = 'idle' | 'connecting' | 'open' | 'closed' | 'error'

export type EventType =
  | 'RUN_STARTED' | 'ANALYSIS_STARTED' | 'SECURITY_TEST_STARTED' | 'FAILURE_DETECTED'
  | 'ROOT_CAUSE_FOUND' | 'REPAIR_STARTED' | 'PATCH_GENERATED' | 'PATCH_VALIDATED'
  | 'SANDBOX_STARTED' | 'TESTS_COMPLETED' | 'EVALUATION_COMPLETED' | 'APPROVAL_REQUIRED'
  | 'REPAIR_APPROVED' | 'REPAIR_REJECTED' | 'RUN_COMPLETED' | 'RUN_FAILED'

export interface WsMessage {
  run_id: string
  event_type: EventType | string
  status: string
  message: string
  timestamp: string
  data?: Record<string, any>
}

export interface NodeState { status: Status; log: string; t0?: number; ms?: number }
export interface LogLine { t: string; type: string; msg: string }
export interface Attack { id: number; t: string; name: string; kind: 'probe' | 'blocked' | 'breach'; detail?: string; bypass?: string }
export interface Failure { type: string; cause: string; where: string; cwe?: string; sev?: string; fix?: string; evidence?: string[] }
export interface Compare { pass: [number, number]; latency: [number, number]; tokens: [number, number]; simulated?: boolean }

export interface SwarmState {
  nodes: Record<string, NodeState>
  logs: LogLine[]
  diff: string | null
  failure: Failure | null
  needs: boolean
  decision: 'approved' | 'rejected' | 'blocked' | null
  done: boolean
  attacks: Attack[]
  breach: { payload: string; bypass: string } | null
  surface: number
  confidence: number | null
  rationale: string | null
  stack: string | null
  regression: { pass: number; total: number } | null
  compare: Compare | null
}

export interface Metrics { mttd_ms?: number; mttr_ms?: number; patch_pass_rate?: number; guardrail_catch_rate?: number; [k: string]: any }
export interface Health { status?: string; uptime?: number | string; active_runs?: number; model?: string; llm_model?: string; [k: string]: any }
export interface RunSummary { run_id: string; status: string; scenario?: string; target_service?: string; created_at?: string; duration_ms?: number; [k: string]: any }
export interface RagHit { id?: string; score?: number; distance?: number; document?: string; text?: string; metadata?: Record<string, any>; [k: string]: any }

export interface ProjectUploadResponse {
  project_id: string
  filename: string
  file_size_bytes: number
  extracted_files_count: number
  extracted_size_bytes: number
  extraction_status: string
  detected_entrypoints: string[]
  detected_tests: string[]
  file_tree: string[]
  created_at: string
}

export interface ProjectAnalyzeResponse {
  run_id: string
  project_id: string
  status: string
  scenario: string
  created_at: string
  message: string
}

export interface ProjectInfo {
  project_id: string
  total_files: number
  python_files: string[]
  entrypoints: string[]
  tests: string[]
  file_tree: string[]
  tools_discovered: Array<{ name: string; file: string; parameters: string[]; dangerous_write: boolean }>
  prompts_discovered: Array<{ name: string; content: string; file: string }>
  has_tests: boolean
  extracted_path: string
}

