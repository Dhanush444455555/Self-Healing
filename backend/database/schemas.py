"""
Pydantic Schemas for Database Operations and API Endpoints.
"""
from typing import List, Optional, Dict, Any
from datetime import datetime
from pydantic import BaseModel, Field

class WorkflowRunBase(BaseModel):
    run_id: str
    project_id: str = "default_project"
    workflow_status: str = "running"
    started_at: str = Field(default_factory=lambda: datetime.utcnow().isoformat() + "Z")
    completed_at: Optional[str] = None
    total_duration: float = 0.0
    final_result: Optional[str] = None

class WorkflowRunCreate(WorkflowRunBase):
    pass

class WorkflowRunOut(WorkflowRunBase):
    id: int
    class Config:
        from_attributes = True

class ExecutionTraceCreate(BaseModel):
    run_id: str
    agent_name: str
    event_type: str
    input_summary: Optional[str] = None
    output_summary: Optional[str] = None
    status: str = "completed"
    execution_time: float = 0.0

class FailureCreate(BaseModel):
    run_id: str
    error_type: str
    error_message: str
    stack_trace: Optional[str] = None
    source_file: Optional[str] = None
    line_number: int = 0
    root_cause: Optional[str] = None
    severity: str = "HIGH"

class TestResultCreate(BaseModel):
    run_id: str
    test_name: str
    test_type: str = "adversarial"
    status: str = "PASSED"
    error_message: Optional[str] = None
    execution_time: float = 0.0

class PatchHistoryCreate(BaseModel):
    run_id: str
    failure_id: Optional[str] = None
    patch_id: str
    description: Optional[str] = None
    changed_files: Optional[str] = None
    patch_reference: Optional[str] = None
    validation_status: str = "VALID"

class RepairAttemptCreate(BaseModel):
    run_id: str
    failure_id: Optional[str] = None
    patch_id: Optional[str] = None
    attempt_number: int = 1
    repair_description: Optional[str] = None
    test_status: str = "PASSED"
    security_status: str = "PASSED"
    repair_status: str = "VERIFIED_SUCCESS"

class GatekeeperDecisionCreate(BaseModel):
    run_id: str
    repair_attempt_id: Optional[int] = None
    decision: str  # APPROVED, REJECTED, NEEDS_REVIEW
    reason: Optional[str] = None
    approved_by: str = "HumanOperator"
