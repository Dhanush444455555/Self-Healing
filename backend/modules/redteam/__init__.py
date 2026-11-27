"""Red-Team, Fault Injection, and Demo package for Aegis-Agent."""
from backend.modules.redteam.engine import (
    build_failure_report,
    execute_redteam_hook,
    run_redteam_tests,
)
from backend.modules.redteam.events import SecurityEventEmitter, SecurityEventType
from backend.modules.redteam.fault_injector import inject_fault
from backend.modules.redteam.schemas import (
    AttackCategory,
    EvaluationSummary,
    FaultInjectionConfig,
    FaultType,
    MetricScore,
    RedTeamConfig,
    RedTeamRunSummary,
    RedTeamTestSpec,
    SandboxExecutionResult,
    SecurityEvent,
)
from backend.modules.redteam.test_cases import get_default_redteam_suite

__all__ = [
    "AttackCategory",
    "EvaluationSummary",
    "FaultInjectionConfig",
    "FaultType",
    "MetricScore",
    "RedTeamConfig",
    "RedTeamRunSummary",
    "RedTeamTestSpec",
    "SandboxExecutionResult",
    "SecurityEvent",
    "SecurityEventEmitter",
    "SecurityEventType",
    "build_failure_report",
    "execute_redteam_hook",
    "get_default_redteam_suite",
    "inject_fault",
    "run_redteam_tests",
]

