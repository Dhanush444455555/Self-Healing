"""
Gatekeeper Agent: Implements the human-in-the-loop release gate and policy enforcement.
Provides clean hook for Member 3.
"""
from typing import Optional
from backend.schemas.models import RunResult, RunStatus, ReleaseDecision

class GatekeeperAgent:
    def __init__(self):
        self._custom_gatekeeper_hook = None

    def register_custom_hook(self, hook_fn):
        self._custom_gatekeeper_hook = hook_fn

    async def evaluate_release(self, run: RunResult) -> RunResult:
        if self._custom_gatekeeper_hook:
            return await self._custom_gatekeeper_hook(run)

        # Check if tests were 100% passed without failures (e.g. nominal success scenario)
        failed_tests = [t for t in run.test_cases if not t.passed]
        if not failed_tests and not run.failure_report:
            run.status = RunStatus.APPROVED
            run.current_stage = "completed"
            run.release_decision = ReleaseDecision(
                approved=True,
                decision_by="automated_policy",
                reviewer="AegisPolicyEngine",
                comment_or_reason="All test suites passed nominally. Deployed automatically.",
                applied_to_registry=True
            )
            return run

        # Check if max repair attempts were exceeded without verification
        if run.repair_attempts >= 2 and (not run.regression_results or not run.regression_results[-1].verified):
            run.status = RunStatus.REJECTED
            run.current_stage = "completed"
            run.release_decision = ReleaseDecision(
                approved=False,
                decision_by="policy_enforcement",
                reviewer="AegisGatekeeper",
                comment_or_reason="Exceeded maximum repair attempts (2) without passing regression verification. Release rejected.",
                applied_to_registry=False
            )
            return run

        # If patch was synthesized and verified by regression sandbox -> Pause for human operator approval
        latest_regression = run.regression_results[-1] if run.regression_results else None
        if latest_regression and latest_regression.verified:
            run.status = RunStatus.AWAITING_APPROVAL
            run.current_stage = "gatekeeper"
            return run

        return run

gatekeeper_agent = GatekeeperAgent()
