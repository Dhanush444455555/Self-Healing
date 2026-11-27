"""Adapter integrating Member 2's evaluation/sandbox modules, Pytest, and DeepEval."""

from __future__ import annotations

import os
import re
import shlex
import subprocess
import sys
from pathlib import Path
from typing import Any, Protocol, runtime_checkable

from backend.modules.forensics.models import (
    EvaluationResult,
    RepairResult,
    RootCauseDiagnosis,
)

_PYTEST_PASSED_RE = re.compile(r"(\d+)\s+passed")
_PYTEST_FAILED_RE = re.compile(r"(\d+)\s+(?:failed|error|errors)")


@runtime_checkable
class Member2EvaluationProtocol(Protocol):
    """Contract expected from Member 2's backend/modules/evaluation interface."""

    def evaluate(
        self,
        workspace_path: str,
        changed_files: list[str],
        diff_text: str,
        diagnosis: dict[str, Any],
        test_command: str | None = None,
    ) -> dict[str, Any]:
        """Run security, regression, and quality evaluation on a candidate patch."""
        ...


class PytestRegressionRunner:
    """Executes real software regression tests via pytest inside the isolated workspace."""

    def __init__(self, timeout_seconds: int = 60) -> None:
        self.timeout_seconds = timeout_seconds

    def run(
        self,
        workspace_path: str | Path,
        test_command: str | None = None,
    ) -> tuple[bool, int, int, int, str]:
        """Run pytest and return (passed, total, passed_count, failed_count, output)."""
        ws = Path(workspace_path).resolve()
        if test_command:
            parts = shlex.split(test_command)
            if parts and parts[0] in ("pytest", "py.test"):
                cmd = [sys.executable, "-m", "pytest", *parts[1:]]
            else:
                cmd = parts
        else:
            cmd = [sys.executable, "-m", "pytest", "-q"]

        env = os.environ.copy()
        existing_pp = env.get("PYTHONPATH", "")
        env["PYTHONPATH"] = f"{ws}{os.pathsep}{existing_pp}" if existing_pp else str(ws)

        try:
            proc = subprocess.run(
                cmd,
                cwd=str(ws),
                env=env,
                capture_output=True,
                text=True,
                timeout=self.timeout_seconds,
                check=False,
            )
        except subprocess.TimeoutExpired:
            return False, 0, 0, 1, f"Regression tests timed out after {self.timeout_seconds}s."
        except OSError as exc:
            return False, 0, 0, 1, f"Failed to run test command: {exc}"

        output = "\n".join(part for part in (proc.stdout, proc.stderr) if part).strip()
        passed_count = sum(int(m) for m in _PYTEST_PASSED_RE.findall(output))
        failed_count = sum(int(m) for m in _PYTEST_FAILED_RE.findall(output))
        total = passed_count + failed_count
        tests_passed = proc.returncode == 0
        return tests_passed, total, passed_count, failed_count, output


class _Member2HookBridge:
    """Adapts Member 2's async verify_patch_hook to Member2EvaluationProtocol."""

    def __init__(self, verify_hook: Any) -> None:
        self._verify_hook = verify_hook

    def evaluate(
        self,
        workspace_path: str,
        changed_files: list[str],
        diff_text: str,
        diagnosis: dict[str, Any],
        test_command: str | None = None,
    ) -> dict[str, Any]:
        import asyncio
        from backend.schemas.models import PatchProposal

        patch = PatchProposal(
            patch_id="member3_patch",
            attempt_number=1,
            target_file=changed_files[0] if changed_files else "unknown",
            unified_diff=diff_text,
            original_snippet="",
            patched_snippet=diff_text[:2000],
            rationale=diagnosis.get("root_cause", ""),
        )
        reg = asyncio.run(self._verify_hook(patch, "recoverable_failure"))
        total = max(1, reg.total_tests)
        score = round(reg.passed_tests / total, 2)
        return {
            "evaluation_available": True,
            "tests_passed": reg.verified and reg.failed_tests == 0,
            "regression_detected": not reg.verified or reg.failed_tests > 0,
            "security_passed": reg.verified,
            "evaluation_score": score,
            "critical_errors_remaining": not reg.verified,
            "test_total": reg.total_tests,
            "test_passed_count": reg.passed_tests,
            "test_failed_count": reg.failed_tests,
            "test_output": "\n".join(reg.logs),
            "evaluation_notes": ["Evaluated via Member 2 verify_patch_hook."],
            "is_mock": False,
        }


def _evaluate_reasoning_with_deepeval(
    diagnosis: RootCauseDiagnosis,
    repair: RepairResult,
) -> tuple[float, bool, str]:
    """Evaluate AI repair reasoning using DeepEval when LLM judge keys exist, else mock."""
    has_judge_key = bool(os.getenv("OPENAI_API_KEY")) and os.getenv(
        "AEGIS_MOCK_MODE", ""
    ).lower() != "true"

    if has_judge_key:
        try:
            from deepeval.metrics import GEval
            from deepeval.test_case import LLMTestCase, LLMTestCaseParams

            metric = GEval(
                name="RepairReasoningAlignment",
                criteria=(
                    "Evaluate whether the code patch addresses the diagnosed root cause "
                    "without introducing unrelated modifications."
                ),
                evaluation_params=[
                    LLMTestCaseParams.INPUT,
                    LLMTestCaseParams.ACTUAL_OUTPUT,
                ],
                threshold=0.7,
            )
            test_case = LLMTestCase(
                input=f"Root cause: {diagnosis.root_cause}\nEvidence: {diagnosis.evidence}",
                actual_output=f"Changed files: {repair.changed_files}\nDiff:\n{repair.diff_text[:2000]}",
            )
            metric.measure(test_case)
            score = float(metric.score or 0.0)
            return round(min(1.0, max(0.0, score)), 2), False, (
                f"DeepEval GEval score={score:.2f}"
            )
        except Exception as exc:  # pragma: no cover - defensive fallback
            return 0.75, True, f"[MOCK DEEPEVAL] Fallback after DeepEval error: {exc}"

    # Deterministic heuristic mock score when no external LLM judge key is available.
    score = 0.88 if (repair.patch_generated and repair.patch_valid and not diagnosis.insufficient_evidence) else 0.3
    return score, True, "[MOCK DEEPEVAL] Local heuristic score (no OPENAI_API_KEY configured)."


class EvaluationAdapter:
    """Bridges Member 2's evaluation module with Pytest regression checks and DeepEval."""

    def __init__(
        self,
        member2_evaluator: Member2EvaluationProtocol | None = None,
        pytest_runner: PytestRegressionRunner | None = None,
        mock_security_passed: bool = True,
    ) -> None:
        self._member2 = member2_evaluator or self._discover_member2_evaluator()
        self._pytest_runner = pytest_runner or PytestRegressionRunner()
        self._mock_security_passed = mock_security_passed

    @staticmethod
    def _discover_member2_evaluator() -> Member2EvaluationProtocol | None:
        """Dynamically bind to Member 2's evaluation module when present in the repo."""
        try:
            import importlib

            mod = importlib.import_module("backend.modules.evaluation")
            candidate = getattr(mod, "evaluator", None) or getattr(mod, "EvaluationService", None)
            if callable(candidate) and not isinstance(candidate, Member2EvaluationProtocol):
                candidate = candidate()
            if isinstance(candidate, Member2EvaluationProtocol):
                return candidate

            # Bridge Member 2's verify_patch_hook / evaluate_test_results when present.
            verify_hook = getattr(mod, "verify_patch_hook", None)
            if callable(verify_hook):
                return _Member2HookBridge(verify_hook)
        except ImportError:
            return None
        return None

    def evaluate(
        self,
        repair: RepairResult,
        diagnosis: RootCauseDiagnosis,
        test_command: str | None = None,
    ) -> EvaluationResult:
        """Evaluate a candidate repair using Member 2, Pytest, and DeepEval."""
        if not repair.patch_generated or not repair.patch_valid:
            return EvaluationResult(
                evaluation_available=True,
                tests_passed=False,
                regression_detected=True,
                security_passed=False,
                evaluation_score=0.0,
                critical_errors_remaining=True,
                evaluation_notes=["Skipped test execution because patch is invalid or empty."],
                is_mock=repair.is_mock,
            )

        # Prefer Member 2's evaluation interface when integrated, unless explicit test_command is specified.
        if self._member2 is not None and test_command is None:
            try:
                raw = self._member2.evaluate(
                    workspace_path=repair.isolated_workspace_path,
                    changed_files=repair.changed_files,
                    diff_text=repair.diff_text,
                    diagnosis=diagnosis.model_dump(),
                    test_command=test_command,
                )
                return EvaluationResult.model_validate(raw)
            except Exception as exc:
                return EvaluationResult(
                    evaluation_available=False,
                    tests_passed=False,
                    regression_detected=True,
                    security_passed=False,
                    evaluation_score=0.0,
                    critical_errors_remaining=True,
                    evaluation_notes=[f"Member 2 evaluation interface failed: {exc}"],
                )

        # Local adapter path: real Pytest regression run + DeepEval reasoning score + mock security check.
        tests_passed, total, passed_cnt, failed_cnt, test_out = self._pytest_runner.run(
            workspace_path=repair.isolated_workspace_path,
            test_command=test_command,
        )
        deepeval_score, deepeval_mock, deepeval_note = _evaluate_reasoning_with_deepeval(
            diagnosis=diagnosis,
            repair=repair,
        )

        security_passed = self._mock_security_passed and not repair.validation_result.blocked_files
        notes = [
            deepeval_note,
            "[MOCK MEMBER-2 SECURITY] Using adapter security check until Member 2 module is wired.",
        ]

        # Software correctness rule: a good DeepEval score must NEVER approve failing pytest!
        if tests_passed and security_passed:
            combined_score = round((0.7 * 1.0) + (0.3 * deepeval_score), 2)
        else:
            combined_score = round(min(0.4, 0.3 * deepeval_score), 2)

        return EvaluationResult(
            evaluation_available=True,
            tests_passed=tests_passed,
            regression_detected=not tests_passed,
            security_passed=security_passed,
            evaluation_score=combined_score,
            deepeval_score=deepeval_score,
            critical_errors_remaining=not tests_passed,
            test_total=total,
            test_passed_count=passed_cnt,
            test_failed_count=failed_cnt,
            test_output=test_out,
            security_findings=[] if security_passed else ["Blocked file or security check failed."],
            evaluation_notes=notes,
            is_mock=deepeval_mock or repair.is_mock,
        )


def evaluate_repair(
    repair: RepairResult,
    diagnosis: RootCauseDiagnosis,
    test_command: str | None = None,
    member2_evaluator: Member2EvaluationProtocol | None = None,
) -> EvaluationResult:
    """Public Member-1 integration entrypoint for evaluating a repair patch."""
    return EvaluationAdapter(member2_evaluator=member2_evaluator).evaluate(
        repair=repair,
        diagnosis=diagnosis,
        test_command=test_command,
    )
