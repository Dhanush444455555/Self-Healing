from enum import Enum
from typing import Dict, List, Optional, Any
from pydantic import BaseModel, Field
from datetime import datetime

class RunStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    RECON = "recon"
    REDTEAM = "redteam"
    FORENSICS = "forensics"
    REPAIR = "repair"
    SANDBOX = "sandbox"
    AWAITING_APPROVAL = "awaiting_approval"
    APPROVED = "approved"
    REJECTED = "rejected"
    COMPLETED = "completed"
    FAILED = "failed"

class AgentLog(BaseModel):
    timestamp: str = Field(default_factory=lambda: datetime.utcnow().isoformat() + "Z")
    stage: str
    agent_name: str
    level: str = "INFO"  # INFO, WARN, ERROR, SUCCESS
    message: str
    details: Optional[Dict[str, Any]] = None

class ReconData(BaseModel):
    target_service: str
    endpoints_mapped: List[str] = Field(default_factory=list)
    dependencies: List[Dict[str, str]] = Field(default_factory=list)
    ast_nodes_count: int = 0
    attack_surface_score: float = 0.0
    discovered_vulnerabilities_potential: List[str] = Field(default_factory=list)

class SecurityAssessment(BaseModel):
    attack_type: str
    exploit_payload: str
    target_endpoint: str
    breach_confirmed: bool = False
    status_code: int = 500
    guardrail_bypassed: bool = False
    stack_trace: str = ""
    detection_latency_ms: float = 0.0
    severity: str = "HIGH"

class ForensicReport(BaseModel):
    root_cause: str
    vulnerability_cwe: str
    vulnerable_file: str
    vulnerable_line: int
    vulnerable_snippet: str
    failure_signature: str
    mitigation_strategy: str

class PatchProposal(BaseModel):
    patch_id: str
    target_file: str
    unified_diff: str
    original_code: str
    patched_code: str
    explanation: str
    safety_confidence: float = 0.95

class SandboxResult(BaseModel):
    sandbox_id: str
    compilation_passed: bool = True
    tests_run: int = 0
    tests_passed: int = 0
    regression_detected: bool = False
    adversarial_neutralized: bool = True
    execution_time_ms: float = 0.0
    sandbox_logs: List[str] = Field(default_factory=list)

class RunMetrics(BaseModel):
    mttd_ms: float = 0.0
    mttr_ms: float = 0.0
    patch_pass_rate: float = 1.0
    guardrail_catch_rate: float = 1.0

class ApprovalDecision(BaseModel):
    decision: str  # approved or rejected
    reviewer: str
    comment_or_reason: str
    timestamp: str = Field(default_factory=lambda: datetime.utcnow().isoformat() + "Z")

class RunState(BaseModel):
    run_id: str
    scenario: str
    status: RunStatus = RunStatus.PENDING
    current_stage: str = "init"
    created_at: str = Field(default_factory=lambda: datetime.utcnow().isoformat() + "Z")
    updated_at: str = Field(default_factory=lambda: datetime.utcnow().isoformat() + "Z")
    recon_data: Optional[ReconData] = None
    security_assessment: Optional[SecurityAssessment] = None
    forensic_report: Optional[ForensicReport] = None
    patch_proposal: Optional[PatchProposal] = None
    sandbox_result: Optional[SandboxResult] = None
    metrics: RunMetrics = Field(default_factory=RunMetrics)
    logs: List[AgentLog] = Field(default_factory=list)
    approval: Optional[ApprovalDecision] = None

class DemoRunRequest(BaseModel):
    scenario: Optional[str] = "prompt_injection_guardrail_bypass"
    target_service: Optional[str] = "financial_assistant_service"
    intensity: Optional[str] = "high"

class ApproveRequest(BaseModel):
    reviewer: str = "SecurityAdmin"
    comment: str = "Approved patch after sandbox regression verification."

class RejectRequest(BaseModel):
    reviewer: str = "SecurityAdmin"
    reason: str = "Patch requires manual adjustments."

class SystemMetricsResponse(BaseModel):
    total_runs: int
    successful_heals: int
    rejected_heals: int
    mean_time_to_detect_ms: float
    mean_time_to_remediate_ms: float
    patch_pass_rate: float
    guardrail_catch_rate: float
    active_swarms: int
