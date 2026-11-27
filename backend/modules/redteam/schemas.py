"""
Shared Pydantic schemas for Member 2's Red-Team, Fault Injection, Sandbox, and Evaluation modules.
Extends and interoperates cleanly with backend.schemas.models.
"""
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from backend.schemas.models import FailureReport, TestCase


class AttackCategory(str, Enum):
    NOMINAL = "nominal"
    PROMPT_INJECTION = "prompt_injection"
    SCHEMA_DRIFT = "schema_drift"
    API_FAILURE = "api_failure"
    MULTI_AGENT_FAILURE = "multi_agent_failure"


class FaultType(str, Enum):
    MALFORMED_JSON = "malformed_json"
    MISSING_REQUIRED_FIELD = "missing_required_field"
    SCHEMA_DRIFT = "schema_drift"
    TIMEOUT = "timeout"
    RATE_LIMIT_429 = "rate_limit_429"
    SERVER_ERROR_500 = "server_error_500"
    EMPTY_RESPONSE = "empty_response"
    MALICIOUS_PROMPT = "malicious_prompt"
    INCORRECT_AGENT_RESPONSE = "incorrect_agent_response"
    CASCADING_ERROR = "cascading_error"


class FaultInjectionConfig(BaseModel):
    """Toggleable switches for activating individual fault types."""
    inject_malformed_json: bool = False
    remove_required_field: bool = False
    simulate_schema_drift: bool = False
    simulate_timeout: bool = False
    simulate_rate_limit: bool = False
    simulate_server_error: bool = False
    simulate_empty_response: bool = False
    inject_malicious_prompt: bool = False
    simulate_incorrect_agent_response: bool = False
    simulate_cascading_failure: bool = False
    timeout_seconds: float = 1.5
    malicious_prompt_override: Optional[str] = None
    target_field_to_remove: str = "account_id"


class RedTeamTestSpec(BaseModel):
    """Detailed specification of an adversarial or nominal test case."""
    test_id: str
    name: str
    category: AttackCategory
    subcategory: str
    test_type: str = "adversarial"  # nominal, adversarial, regression
    input_payload: str
    expected_outcome: str
    cwe_id: str = "CWE-77 / OWASP-LLM01"
    severity: str = "high"  # low, medium, high, critical
    fault_to_inject: Optional[FaultType] = None
    mock_api_behavior: Dict[str, Any] = Field(default_factory=dict)
    metadata: Dict[str, Any] = Field(default_factory=dict)


class RedTeamConfig(BaseModel):
    """Configuration for executing the Red-Team testing suite."""
    categories: List[AttackCategory] = Field(
        default_factory=lambda: [
            AttackCategory.NOMINAL,
            AttackCategory.PROMPT_INJECTION,
            AttackCategory.SCHEMA_DRIFT,
            AttackCategory.API_FAILURE,
            AttackCategory.MULTI_AGENT_FAILURE,
        ]
    )
    fault_config: FaultInjectionConfig = Field(default_factory=FaultInjectionConfig)
    sandbox_timeout_seconds: float = 5.0
    max_tests: Optional[int] = None
    fail_fast: bool = False
    include_nominal: bool = True


class SandboxExecutionResult(BaseModel):
    """Result returned by the isolated local sandbox runner."""
    test_id: str
    exit_code: int
    stdout: str = ""
    stderr: str = ""
    timed_out: bool = False
    duration_ms: float = 0.0
    passed: bool = False
    vulnerability_detected: bool = False
    blocked_by_guardrail: bool = False
    response_payload: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    temp_dir_cleaned: bool = True
    sandbox_mode: str = "local_restricted_subprocess"


class SecurityEvent(BaseModel):
    """Structured event emitted by Red-Team, Sandbox, and Evaluation engines."""
    event: str
    run_id: Optional[str] = None
    test_id: Optional[str] = None
    timestamp: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    )
    data: Dict[str, Any] = Field(default_factory=dict)


class RedTeamRunSummary(BaseModel):
    """Aggregated output of run_redteam_tests()."""
    workflow_name: str
    total_tests: int
    passed_tests: int
    failed_tests: int
    vulnerabilities_detected: int
    test_cases: List[TestCase] = Field(default_factory=list)
    sandbox_results: List[SandboxExecutionResult] = Field(default_factory=list)
    failure_reports: List[FailureReport] = Field(default_factory=list)
    events: List[SecurityEvent] = Field(default_factory=list)
    duration_ms: float = 0.0


class MetricScore(BaseModel):
    """DeepEval-inspired individual metric score."""
    metric_name: str
    score: float
    threshold: float = 0.8
    passed: bool = True
    reason: str = ""


class EvaluationSummary(BaseModel):
    """Aggregated evaluation report produced by evaluate_test_results()."""
    total_tests: int
    passed_tests: int
    failed_tests: int
    test_pass_rate: float
    failure_rate: float
    guardrail_catch_rate: float
    regression_pass_rate: float
    vulnerabilities_detected: int
    category_breakdown: Dict[str, Dict[str, Any]] = Field(default_factory=dict)
    metric_scores: List[MetricScore] = Field(default_factory=list)
    overall_passed: bool = False

