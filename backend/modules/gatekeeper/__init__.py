"""Release Gatekeeper module for Aegis-Agent (Member 3)."""

from backend.modules.gatekeeper.approval_rules import ApprovalPolicy, evaluate_approval_rules
from backend.modules.gatekeeper.evaluation_adapter import (
    EvaluationAdapter,
    Member2EvaluationProtocol,
    PytestRegressionRunner,
    evaluate_repair,
)
from backend.modules.gatekeeper.release_gate import ReleaseGate, decide_release
from backend.modules.gatekeeper.rollback import RollbackManager

__all__ = [
    "ApprovalPolicy",
    "EvaluationAdapter",
    "Member2EvaluationProtocol",
    "PytestRegressionRunner",
    "ReleaseGate",
    "RollbackManager",
    "decide_release",
    "evaluate_approval_rules",
    "evaluate_repair",
]
