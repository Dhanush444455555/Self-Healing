"""Release Gatekeeper deciding approval, rejection, or human review for repairs."""

from __future__ import annotations

from backend.modules.forensics.models import (
    EvaluationResult,
    GateDecision,
    GatekeeperResult,
    RepairResult,
)
from backend.modules.gatekeeper.approval_rules import ApprovalPolicy, evaluate_approval_rules
from backend.modules.gatekeeper.rollback import RollbackManager
from backend.modules.repair.git_manager import GitManager, IsolatedWorkspace


class ReleaseGate:
    """Evaluates repair and verification outputs and enforces safe rollback on rejection."""

    def __init__(
        self,
        policy: ApprovalPolicy | None = None,
        rollback_manager: RollbackManager | None = None,
    ) -> None:
        self.policy = policy or ApprovalPolicy()
        self.rollback_manager = rollback_manager or RollbackManager()

    def decide(
        self,
        repair: RepairResult,
        evaluation: EvaluationResult | None,
        workspace: IsolatedWorkspace | None = None,
        git_manager: GitManager | None = None,
        cleanup_on_reject: bool = False,
    ) -> GatekeeperResult:
        """Make final gatekeeper decision and revert isolated workspace if not approved."""
        decision, reasons, human_approval_required = evaluate_approval_rules(
            repair=repair,
            evaluation=evaluation,
            policy=self.policy,
        )

        rollback_executed = False
        rollback_reason: str | None = None

        if decision != GateDecision.APPROVED and workspace is not None and git_manager is not None:
            rollback_reason = "; ".join(reasons)
            record = self.rollback_manager.revert(
                run_id=repair.run_id,
                workspace=workspace,
                git_manager=git_manager,
                reason=rollback_reason,
                cleanup_worktree=cleanup_on_reject,
            )
            rollback_executed = record.success

        return GatekeeperResult(
            run_id=repair.run_id,
            decision=decision,
            reasons=reasons,
            human_approval_required=human_approval_required,
            approved_for_staging=decision == GateDecision.APPROVED,
            rollback_executed=rollback_executed,
            rollback_reason=rollback_reason,
        )


def decide_release(
    repair: RepairResult,
    evaluation: EvaluationResult | None,
    policy: ApprovalPolicy | None = None,
    workspace: IsolatedWorkspace | None = None,
    git_manager: GitManager | None = None,
) -> GatekeeperResult:
    """Public Member-1 integration entrypoint for release gatekeeper decision."""
    return ReleaseGate(policy=policy).decide(
        repair=repair,
        evaluation=evaluation,
        workspace=workspace,
        git_manager=git_manager,
    )
