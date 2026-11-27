"""Shared Pydantic v2 data models for Member 3's Self-Healing Engine.

These models define the structured contracts across Forensics, Repair,
Gatekeeper, and Metrics, and align with Member 1's LangGraph state and
Member 2's evaluation interface.
"""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, Field


class ErrorCategory(str, Enum):
    """Supported failure categories produced by the Forensics classifier."""

    SYNTAX_ERROR = "SyntaxError"
    RUNTIME_ERROR = "RuntimeError"
    IMPORT_ERROR = "ImportError"
    TYPE_ERROR = "TypeError"
    API_FAILURE = "APIError"
    TEST_FAILURE = "TestError"
    CONFIGURATION_ERROR = "ConfigurationError"
    UNKNOWN_ERROR = "UnknownError"


class GateDecision(str, Enum):
    """Possible decisions emitted by the Release Gatekeeper."""

    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    NEEDS_REVIEW = "NEEDS_REVIEW"


class FailureReport(BaseModel):
    """Failure payload received from Member 1's LangGraph workflow."""

    run_id: str = Field(..., min_length=1, description="Unique workflow run identifier.")
    workflow_name: str = Field(default="aegis_workflow", description="Name of the LangGraph workflow.")
    failed_component: str = Field(
        default="unknown_component",
        description="Failing agent, node, or service name.",
    )
    error_message: str = Field(default="", description="Primary error or exception message.")
    stack_trace: str = Field(default="", description="Raw Python or runner stack trace.")
    logs: list[str] = Field(default_factory=list, description="Execution log lines around the failure.")
    langfuse_trace_id: str | None = Field(
        default=None,
        description="Optional Langfuse trace ID associated with the failed execution.",
    )
    workspace_path: str | None = Field(
        default=None,
        description="Repository or sandbox workspace path where the failure occurred.",
    )
    target_files: list[str] = Field(
        default_factory=list,
        description="Hinted source files related to the failing step.",
    )
    test_command: str | None = Field(
        default=None,
        description="Pytest command to verify the failing behavior and regression suite.",
    )
    metadata: dict[str, Any] = Field(default_factory=dict, description="Additional workflow metadata.")


class StackFrame(BaseModel):
    """Parsed stack trace frame."""

    file_path: str
    line_number: int | None = None
    function_name: str | None = None
    code_line: str | None = None


class TraceAnalysisResult(BaseModel):
    """Structured output from TraceAnalyzer."""

    run_id: str
    langfuse_trace_id: str | None = None
    langfuse_connected: bool = False
    failed_component: str = "unknown_component"
    error_type: str = "UnknownError"
    error_message: str = ""
    stack_frames: list[StackFrame] = Field(default_factory=list)
    affected_files: list[str] = Field(default_factory=list)
    affected_functions: list[str] = Field(default_factory=list)
    line_numbers: list[int] = Field(default_factory=list)
    relevant_logs: list[str] = Field(default_factory=list)
    evidence: list[str] = Field(default_factory=list)
    raw_traceback: str = ""


class ClassificationResult(BaseModel):
    """Structured output from ErrorClassifier."""

    category: ErrorCategory
    error_type: str
    confidence: float = Field(..., ge=0.0, le=1.0)
    matched_patterns: list[str] = Field(default_factory=list)
    severity: Literal["low", "medium", "high", "critical"] = "medium"


class RootCauseDiagnosis(BaseModel):
    """Structured root-cause diagnosis returned by RootCauseAnalyzer."""

    error_type: str
    error_category: ErrorCategory = ErrorCategory.UNKNOWN_ERROR
    failed_component: str
    root_cause: str
    affected_file: str | None = None
    affected_files: list[str] = Field(default_factory=list)
    affected_function: str | None = None
    line_number: int | None = None
    confidence: float = Field(..., ge=0.0, le=1.0)
    evidence: list[str] = Field(default_factory=list)
    insufficient_evidence: bool = False
    suggested_fix_scope: str = ""


class PatchGenerationResult(BaseModel):
    """Result returned by PatchGenerator (Aider integration)."""

    run_id: str
    patch_generated: bool
    mode: Literal["aider_sdk", "aider_cli", "mock"] = "aider_cli"
    is_mock: bool = False
    changed_files: list[str] = Field(default_factory=list)
    diff_text: str = ""
    summary: str = ""
    command_used: list[str] = Field(default_factory=list)
    error: str | None = None
    duration_seconds: float = 0.0


class PatchValidationResult(BaseModel):
    """Result returned by PatchValidator."""

    valid: bool
    reasons: list[str] = Field(default_factory=list)
    checked_files: list[str] = Field(default_factory=list)
    blocked_files: list[str] = Field(default_factory=list)
    syntax_errors: dict[str, str] = Field(default_factory=dict)
    is_empty: bool = False


class RepairResult(BaseModel):
    """Combined repair coordinate output from RepairEngine."""

    run_id: str
    workspace_path: str
    isolated_workspace_path: str
    repair_branch: str
    original_branch: str
    original_commit: str | None = None
    patch_generated: bool
    patch_valid: bool
    changed_files: list[str] = Field(default_factory=list)
    diff_text: str = ""
    patch_result: PatchGenerationResult
    validation_result: PatchValidationResult
    retry_count: int = 1
    duration_seconds: float = 0.0
    is_mock: bool = False


class EvaluationResult(BaseModel):
    """Evaluation output from Member 2's evaluation module (or adapter)."""

    evaluation_available: bool = True
    tests_passed: bool = False
    regression_detected: bool = True
    security_passed: bool = False
    evaluation_score: float = Field(default=0.0, ge=0.0, le=1.0)
    deepeval_score: float | None = Field(default=None, ge=0.0, le=1.0)
    critical_errors_remaining: bool = False
    test_total: int = 0
    test_passed_count: int = 0
    test_failed_count: int = 0
    test_output: str = ""
    security_findings: list[str] = Field(default_factory=list)
    evaluation_notes: list[str] = Field(default_factory=list)
    is_mock: bool = False


class GatekeeperResult(BaseModel):
    """Final release decision from ReleaseGate."""

    run_id: str
    decision: GateDecision
    reasons: list[str] = Field(default_factory=list)
    human_approval_required: bool = True
    approved_for_staging: bool = False
    rollback_executed: bool = False
    rollback_reason: str | None = None


class RollbackRecord(BaseModel):
    """Audit record created when a rejected patch is reverted."""

    run_id: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    workspace_path: str
    repair_branch: str
    reason: str
    reverted_files: list[str] = Field(default_factory=list)
    success: bool = True
    error: str | None = None


class SelfHealingRunResult(BaseModel):
    """Final structured output for a self-healing run (Section 11 contract)."""

    run_id: str
    status: GateDecision
    error_type: str
    error_category: ErrorCategory = ErrorCategory.UNKNOWN_ERROR
    failed_component: str = "unknown_component"
    root_cause: str
    affected_files: list[str] = Field(default_factory=list)
    patch_generated: bool
    patch_valid: bool
    tests_passed: bool
    security_passed: bool
    evaluation_score: float = Field(default=0.0, ge=0.0, le=1.0)
    retry_count: int = 1
    gatekeeper_decision: GateDecision
    human_approval_required: bool = True
    repair_branch: str | None = None
    diff_text: str = ""
    reasons: list[str] = Field(default_factory=list)
    is_mock: bool = False
    duration_seconds: float = 0.0
    langfuse_trace_id: str | None = None
