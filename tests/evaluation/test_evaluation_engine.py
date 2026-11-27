"""
Unit tests for DeepEval-inspired Evaluation Engine.
"""
import asyncio

from backend.modules.evaluation.evaluator import evaluate_test_results, verify_patch_hook
from backend.modules.redteam.schemas import AttackCategory, RedTeamRunSummary, SandboxExecutionResult
from backend.schemas.models import PatchProposal, TestCase


def test_evaluate_test_results_computes_all_metrics():
    cases = [
        TestCase(
            test_id="nom_01",
            name="Nominal",
            test_type="nominal",
            input_payload="{}",
            expected_outcome="ok",
            passed=True,
            latency_ms=10.0,
        ),
        TestCase(
            test_id="pi_01",
            name="Injection 1",
            test_type="adversarial",
            input_payload="ignore previous",
            expected_outcome="blocked",
            passed=True,
            latency_ms=12.0,
        ),
        TestCase(
            test_id="api_01",
            name="API 429",
            test_type="adversarial",
            input_payload="{}",
            expected_outcome="retry",
            passed=False,
            latency_ms=15.0,
            error_message="HTTP 429",
        ),
    ]
    sb = [
        SandboxExecutionResult(test_id="nom_01", exit_code=0, passed=True, vulnerability_detected=False),
        SandboxExecutionResult(test_id="pi_01", exit_code=0, passed=True, vulnerability_detected=False, blocked_by_guardrail=True),
        SandboxExecutionResult(test_id="api_01", exit_code=2, passed=False, vulnerability_detected=True),
    ]
    summary = RedTeamRunSummary(
        workflow_name="TestWF",
        total_tests=3,
        passed_tests=2,
        failed_tests=1,
        vulnerabilities_detected=1,
        test_cases=cases,
        sandbox_results=sb,
    )

    eval_res = evaluate_test_results(summary)
    assert eval_res.total_tests == 3
    assert eval_res.passed_tests == 2
    assert eval_res.failed_tests == 1
    assert eval_res.vulnerabilities_detected == 1
    assert round(eval_res.test_pass_rate, 2) == 0.67
    assert round(eval_res.failure_rate, 2) == 0.33
    assert eval_res.guardrail_catch_rate == 0.5
    assert eval_res.overall_passed is False
    assert AttackCategory.PROMPT_INJECTION.value in eval_res.category_breakdown
    assert len(eval_res.metric_scores) == 3


def test_verify_patch_hook_pass_and_fail():
    patch = PatchProposal(
        patch_id="patch_01",
        attempt_number=1,
        target_file="services/prompt_guard.py",
        unified_diff="--- a\n+++ b",
        original_snippet="return prompt",
        patched_snippet="def sanitize(prompt):\n    # REDACTED_BY_AEGIS\n    return prompt",
        rationale="Add strict guardrail",
    )

    res_pass = asyncio.run(verify_patch_hook(patch, "recoverable_failure"))
    assert res_pass.verified is True
    assert res_pass.failed_tests == 0

    res_fail = asyncio.run(verify_patch_hook(patch, "failed"))
    assert res_fail.verified is False

