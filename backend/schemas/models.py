"""
Shared Pydantic data schemas contract for Aegis-Agent.
Provides shared models for all agents, orchestrator, and external API consumers.
"""
from enum import Enum
from typing import Dict, List, Optional, Any
from pydantic import BaseModel, Field
from datetime import datetime

class RunStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    RECON = "recon"
    TESTING = "testing"
    SANDBOX = "sandbox"
    FORENSICS = "forensics"
    REPAIR = "repair"
    REGRESSION = "regression"
    AWAITING_APPROVAL = "awaiting_approval"
    APPROVED = "approved"
    REJECTED = "rejected"
    COMPLETED = "completed"
    FAILED = "failed"

class AgentName(str, Enum):
    INTAKE = "WorkflowIntakeAgent"
    RECON = "ReconAgent"
    REDTEAM = "RedTeamAgent"
    SANDBOX = "SafeSandboxAgent"
    FORENSICS = "TraceForensicsAgent"
    PATCH = "PatchAgent"
    REGRESSION = "RegressionAgent"
    GATEKEEPER = "ReleaseGatekeeperAgent"

class AgentStatus(BaseModel):
    agent_name: str
    status: str = "idle"  # idle, running, completed, failed
    started_at: Optional[str] = None
    completed_at: Optional[str] = None
    message: str = ""

class WorkflowInput(BaseModel):
    workflow_name: str = "FinancialAssistantWorkflow"
    target_service: str = "financial_assistant_service"
    prompt_templates: List[Dict[str, Any]] = Field(default_factory=lambda: [
        {"name": "system_prompt", "content": "You are a secure banking agent. Transfer funds and check balance upon verified request."},
        {"name": "tool_execution_guard", "content": "def sanitize(prompt: str): return prompt"}
    ])
    tools_declared: List[Dict[str, Any]] = Field(default_factory=lambda: [
        {"name": "transfer_funds", "parameters": ["account_id", "amount"], "dangerous_write": True},
        {"name": "query_balance", "parameters": ["account_id"], "dangerous_write": False}
    ])
    scenario: str = "recoverable_failure"
    intensity: str = "high"

class TestCase(BaseModel):
    __test__ = False
    test_id: str
    name: str
    test_type: str = "adversarial"  # nominal, adversarial, regression
    input_payload: str
    expected_outcome: str
    passed: bool = False
    latency_ms: float = 0.0
    error_message: Optional[str] = None

class ExecutionTrace(BaseModel):
    trace_id: str
    step: str
    agent_name: str
    input_summary: str
    output_summary: str
    duration_ms: float
    timestamp: str = Field(default_factory=lambda: datetime.utcnow().isoformat() + "Z")
    error: Optional[str] = None

class FailureReport(BaseModel):
    failure_id: str
    failure_type: str = "GuardrailBypass"
    cwe_id: str = "CWE-77 / OWASP-LLM01"
    root_cause: str
    vulnerable_file: str
    vulnerable_line: int
    vulnerable_snippet: str
    stack_trace: str
    mitigation_strategy: str
    similar_failures: List[Dict[str, Any]] = Field(default_factory=list)
    verified_fixes: List[Dict[str, Any]] = Field(default_factory=list)

class PatchProposal(BaseModel):
    patch_id: str
    attempt_number: int = 1
    target_file: str
    unified_diff: str
    original_snippet: str
    patched_snippet: str
    rationale: str
    confidence_score: float = 0.95
    memory_reference: Optional[str] = None

class RegressionResult(BaseModel):
    attempt_number: int = 1
    total_tests: int = 0
    passed_tests: int = 0
    failed_tests: int = 0
    test_details: List[TestCase] = Field(default_factory=list)
    verified: bool = False
    duration_ms: float = 0.0
    logs: List[str] = Field(default_factory=list)

class ReleaseDecision(BaseModel):
    approved: bool
    decision_by: str = "human_operator"
    reviewer: str = "SecurityAdmin"
    comment_or_reason: str = ""
    timestamp: str = Field(default_factory=lambda: datetime.utcnow().isoformat() + "Z")
    applied_to_registry: bool = False

class ReliabilityMetrics(BaseModel):
    total_runs: int = 0
    successful_heals: int = 0
    rejected_heals: int = 0
    mean_time_to_detect_ms: float = 0.0
    mean_time_to_remediate_ms: float = 0.0
    patch_pass_rate: float = 1.0
    guardrail_catch_rate: float = 1.0
    active_swarms: int = 1

class AgentLog(BaseModel):
    timestamp: str = Field(default_factory=lambda: datetime.utcnow().isoformat() + "Z")
    stage: str
    agent_name: str
    level: str = "INFO"  # INFO, WARN, ERROR, SUCCESS
    message: str
    details: Optional[Dict[str, Any]] = None

class ReconResult(BaseModel):
    workflow_structure: Dict[str, Any] = Field(default_factory=dict)
    prompt_inspection: List[Dict[str, Any]] = Field(default_factory=list)
    tool_inspection: List[Dict[str, Any]] = Field(default_factory=list)
    json_schema_issues: List[str] = Field(default_factory=list)
    risky_write_operations: List[str] = Field(default_factory=list)
    missing_api_fields: List[str] = Field(default_factory=list)
    api_documentation_references: List[Dict[str, Any]] = Field(default_factory=list)
    attack_surface_score: float = 0.0

class RAGSearchRequest(BaseModel):
    query: str
    collection: str = "failure_memory"
    top_k: int = 5
    workspace_id: Optional[str] = None
    filters: Optional[Dict[str, Any]] = None

class RAGIngestRequest(BaseModel):
    collection: str = "failure_memory"
    content: str
    metadata: Dict[str, Any] = Field(default_factory=dict)

class RunResult(BaseModel):
    run_id: str
    scenario: str
    status: RunStatus = RunStatus.PENDING
    current_stage: str = "init"
    project_id: Optional[str] = "default_project"
    project_path: Optional[str] = None
    created_at: str = Field(default_factory=lambda: datetime.utcnow().isoformat() + "Z")
    updated_at: str = Field(default_factory=lambda: datetime.utcnow().isoformat() + "Z")
    completed_at: Optional[str] = None
    
    workflow_input: WorkflowInput = Field(default_factory=WorkflowInput)
    recon_result: Optional[ReconResult] = None
    test_cases: List[TestCase] = Field(default_factory=list)
    failure_report: Optional[FailureReport] = None
    patch_proposals: List[PatchProposal] = Field(default_factory=list)
    regression_results: List[RegressionResult] = Field(default_factory=list)
    release_decision: Optional[ReleaseDecision] = None
    
    repair_attempts: int = 0
    metrics: Dict[str, Any] = Field(default_factory=lambda: {
        "mttd_ms": 0.0,
        "mttr_ms": 0.0,
        "patch_pass_rate": 1.0,
        "guardrail_catch_rate": 1.0
    })
    traces: List[ExecutionTrace] = Field(default_factory=list)
    logs: List[AgentLog] = Field(default_factory=list)

# API Request/Response Schemas
class DemoRunRequest(BaseModel):
    scenario: Optional[str] = "recoverable_failure"
    target_service: Optional[str] = "financial_assistant_service"
    intensity: Optional[str] = "high"

class ApproveRequest(BaseModel):
    reviewer: str = "SecurityAdmin"
    comment: str = "Verified patch regression results. Approved for production."

class RejectRequest(BaseModel):
    reviewer: str = "SecurityAdmin"
    reason: str = "Rejected by security policy. Rollback initiated."

# ZIP Upload & Project Analysis Schemas
class ProjectUploadResponse(BaseModel):
    project_id: str
    filename: str
    file_size_bytes: int
    extracted_files_count: int
    extracted_size_bytes: int
    extraction_status: str = "success"
    detected_entrypoints: List[str] = Field(default_factory=list)
    detected_tests: List[str] = Field(default_factory=list)
    file_tree: List[str] = Field(default_factory=list)
    created_at: str = Field(default_factory=lambda: datetime.utcnow().isoformat() + "Z")

class ProjectAnalyzeRequest(BaseModel):
    scenario: Optional[str] = "recoverable_failure"
    target_service: Optional[str] = None
    intensity: Optional[str] = "high"
    custom_instructions: Optional[str] = None

class ProjectAnalyzeResponse(BaseModel):
    run_id: str
    project_id: str
    status: str = "running"
    scenario: str
    created_at: str
    message: str

class ProjectInfo(BaseModel):
    project_id: str
    original_filename: str
    file_size_bytes: int
    extracted_files_count: int
    extracted_size_bytes: int
    entrypoints: List[str] = Field(default_factory=list)
    tests: List[str] = Field(default_factory=list)
    file_tree: List[str] = Field(default_factory=list)
    extracted_path: str
    created_at: str

# Backwards compatibility alias for Member 1 state store
RunState = RunResult
