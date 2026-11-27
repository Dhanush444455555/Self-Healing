"""Deterministic release approval rules for the Gatekeeper module."""

from __future__ import annotations

from pydantic import BaseModel, Field

from backend.modules.forensics.models import (
    EvaluationResult,
    GateDecision,
    RepairResult,
)


class ApprovalPolicy(BaseModel):
    """Configurable threshold and safety policy for patch acceptance."""

    min_evaluation_score: float = Field(default=0.75, ge=0.0, le=1.0)
    require_security_checks: bool = True
    require_human_approval: bool = True


def evaluate_approval_rules(
    repair: RepairResult,
    evaluation: EvaluationResult | None,
    policy: ApprovalPolicy | None = None,
) -> tuple[GateDecision, list[str], bool]:
    """Evaluate whether a repair is APPROVED, REJECTED, or NEEDS_REVIEW.

    Returns:
        (decision, reasons, human_approval_required)
    """
    cfg = policy or ApprovalPolicy()
    reasons: list[str] = []

    if evaluation is None or not evaluation.evaluation_available:
        reasons.append(
            "Required evaluation results are unavailable; manual review required before any merge."
        )
        return GateDecision.NEEDS_REVIEW, reasons, True

    if not repair.patch_generated:
        reasons.append("No patch was generated.")
    if not repair.patch_valid:
        reasons.extend(repair.validation_result.reasons or ["Patch validation failed."])
    if not evaluation.tests_passed:
        reasons.append("Regression tests failed.")
    if evaluation.regression_detected:
        reasons.append("Regression detected in test suite.")
    if cfg.require_security_checks and not evaluation.security_passed:
        reasons.extend(evaluation.security_findings or ["Security checks failed."])
    if evaluation.critical_errors_remaining:
        reasons.append("Critical errors remain after applying patch.")
    if evaluation.evaluation_score < cfg.min_evaluation_score:
        reasons.append(
            f"Evaluation score {evaluation.evaluation_score:.2f} is below required threshold {cfg.min_evaluation_score:.2f}."
        )

    if reasons:
        return GateDecision.REJECTED, reasons, True

    return (
        GateDecision.APPROVED,
        [
            "Patch validation passed.",
            "Regression tests passed with no regressions detected.",
            "Security checks passed.",
            f"Evaluation score {evaluation.evaluation_score:.2f} meets threshold {cfg.min_evaluation_score:.2f}.",
        ],
        cfg.require_human_approval,
    )
