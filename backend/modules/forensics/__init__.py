"""Forensics Engine module for Aegis-Agent (Member 3)."""

from backend.modules.forensics.error_classifier import ErrorClassifier, classify_error
from backend.modules.forensics.models import (
    ClassificationResult,
    ErrorCategory,
    EvaluationResult,
    FailureReport,
    GateDecision,
    GatekeeperResult,
    PatchGenerationResult,
    PatchValidationResult,
    RepairResult,
    RollbackRecord,
    RootCauseDiagnosis,
    SelfHealingRunResult,
    StackFrame,
    TraceAnalysisResult,
)
from backend.modules.forensics.root_cause import RootCauseAnalyzer, identify_root_cause
from backend.modules.forensics.trace_analyzer import TraceAnalyzer, analyze_failure

__all__ = [
    "ClassificationResult",
    "ErrorCategory",
    "ErrorClassifier",
    "EvaluationResult",
    "FailureReport",
    "GateDecision",
    "GatekeeperResult",
    "PatchGenerationResult",
    "PatchValidationResult",
    "RepairResult",
    "RollbackRecord",
    "RootCauseAnalyzer",
    "RootCauseDiagnosis",
    "SelfHealingRunResult",
    "StackFrame",
    "TraceAnalysisResult",
    "TraceAnalyzer",
    "analyze_failure",
    "classify_error",
    "identify_root_cause",
]
