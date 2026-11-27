"""Unit tests for ApprovalRules, ReleaseGate, and RollbackManager."""

from __future__ import annotations

from pathlib import Path

from backend.modules.forensics.models import (
    EvaluationResult,
    GateDecision,
    PatchGenerationResult,
    PatchValidationResult,
    RepairResult,
)
from backend.modules.gatekeeper import ApprovalPolicy, ReleaseGate, decide_release
from backend.modules.repair.git_manager import GitManager


def _make_repair(
    workspace_path: str = "/tmp/ws",
    patch_generated: bool = True,
    patch_valid: bool = True,
) -> RepairResult:
    return RepairResult(
        run_id="run_gate_001",
        workspace_path=workspace_path,
        isolated_workspace_path=workspace_path,
        repair_branch="repair/run_gate_001",
        original_branch="main",
        patch_generated=patch_generated,
        patch_valid=patch_valid,
        changed_files=["app/login.py"] if patch_generated else [],
        diff_text="diff --git a/app/login.py b/app/login.py\n--- a/app/login.py\n+++ b/app/login.py\n" if patch_generated else "",
        patch_result=PatchGenerationResult(
            run_id="run_gate_001",
            patch_generated=patch_generated,
            mode="mock",
            is_mock=True,
        ),
        validation_result=PatchValidationResult(
            valid=patch_valid,
            reasons=[] if patch_valid else ["Syntax error"],
        ),
    )


def test_release_gate_approves_when_all_checks_pass() -> None:
    repair = _make_repair()
    evaluation = EvaluationResult(
        evaluation_available=True,
        tests_passed=True,
        regression_detected=False,
        security_passed=True,
        evaluation_score=0.92,
        deepeval_score=0.9,
        critical_errors_remaining=False,
    )
    res = decide_release(repair=repair, evaluation=evaluation)
    assert res.decision == GateDecision.APPROVED
    assert res.human_approval_required is True
    assert res.rollback_executed is False


def test_release_gate_returns_needs_review_when_evaluation_unavailable() -> None:
    repair = _make_repair()
    evaluation = EvaluationResult(evaluation_available=False)
    res = decide_release(repair=repair, evaluation=evaluation)
    assert res.decision == GateDecision.NEEDS_REVIEW
    assert res.approved_for_staging is False


def test_release_gate_rejects_high_deepeval_when_tests_or_security_fail() -> None:
    repair = _make_repair()
    # Even if DeepEval score is 0.99, failing tests MUST reject!
    failing_tests = EvaluationResult(
        evaluation_available=True,
        tests_passed=False,
        regression_detected=True,
        security_passed=True,
        evaluation_score=0.95,
        deepeval_score=0.99,
        critical_errors_remaining=True,
    )
    res = decide_release(repair=repair, evaluation=failing_tests)
    assert res.decision == GateDecision.REJECTED

    failing_security = EvaluationResult(
        evaluation_available=True,
        tests_passed=True,
        regression_detected=False,
        security_passed=False,
        evaluation_score=0.95,
        security_findings=["Potential command injection introduced"],
    )
    res_sec = decide_release(repair=repair, evaluation=failing_security)
    assert res_sec.decision == GateDecision.REJECTED

    low_score = EvaluationResult(
        evaluation_available=True,
        tests_passed=True,
        regression_detected=False,
        security_passed=True,
        evaluation_score=0.5,
    )
    res_low = decide_release(
        repair=repair,
        evaluation=low_score,
        policy=ApprovalPolicy(min_evaluation_score=0.8),
    )
    assert res_low.decision == GateDecision.REJECTED


def test_release_gate_triggers_rollback_on_rejection(buggy_git_repo: Path) -> None:
    gm = GitManager(buggy_git_repo)
    isolated = gm.create_isolated_workspace("run_rb_001")
    try:
        iso_path = Path(isolated.workspace_path)
        login_file = iso_path / "app" / "login.py"
        login_file.write_text("# bad patch\n", encoding="utf-8")

        repair = _make_repair(workspace_path=str(iso_path), patch_valid=False)
        evaluation = EvaluationResult(
            evaluation_available=True,
            tests_passed=False,
            regression_detected=True,
            security_passed=True,
            evaluation_score=0.2,
        )
        gate = ReleaseGate()
        decision = gate.decide(
            repair=repair,
            evaluation=evaluation,
            workspace=isolated,
            git_manager=gm,
        )
        assert decision.decision == GateDecision.REJECTED
        assert decision.rollback_executed is True
        assert len(gate.rollback_manager.history) == 1
        assert "usernme" in login_file.read_text(encoding="utf-8")
    finally:
        gm.cleanup_worktree(isolated, delete_branch=True)
