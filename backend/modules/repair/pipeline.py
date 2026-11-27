"""End-to-end Self-Healing coordinator callable from Member 1's LangGraph workflow."""

from __future__ import annotations

import time
from typing import Any

from backend.modules.forensics.error_classifier import ErrorClassifier
from backend.modules.forensics.models import (
    EvaluationResult,
    FailureReport,
    GateDecision,
    GatekeeperResult,
    RepairResult,
    SelfHealingRunResult,
)
from backend.modules.forensics.root_cause import RootCauseAnalyzer
from backend.modules.forensics.trace_analyzer import TraceAnalyzer
from backend.modules.gatekeeper.approval_rules import ApprovalPolicy
from backend.modules.gatekeeper.evaluation_adapter import (
    EvaluationAdapter,
    Member2EvaluationProtocol,
)
from backend.modules.gatekeeper.release_gate import ReleaseGate
from backend.modules.metrics.repair_metrics import RepairMetricsTracker, record_repair_metrics
from backend.modules.metrics.trace_logger import TraceLogger
from backend.modules.repair.patch_generator import PatchGenerator
from backend.modules.repair.patch_validator import PatchValidator
from backend.modules.repair.repair_engine import RepairEngine


class SelfHealingPipeline:
    """Orchestrates STEP 1-11 of the self-healing pipeline with bounded retries."""

    def __init__(
        self,
        max_retries: int = 2,
        approval_policy: ApprovalPolicy | None = None,
        patch_generator: PatchGenerator | None = None,
        patch_validator: PatchValidator | None = None,
        evaluation_adapter: EvaluationAdapter | None = None,
        member2_evaluator: Member2EvaluationProtocol | None = None,
        trace_logger: TraceLogger | None = None,
        metrics_tracker: RepairMetricsTracker | None = None,
        cleanup_worktrees: bool = False,
    ) -> None:
        self.max_retries = max(1, max_retries)
        self.trace_analyzer = TraceAnalyzer()
        self.classifier = ErrorClassifier()
        self.root_cause_analyzer = RootCauseAnalyzer(classifier=self.classifier)
        self.repair_engine = RepairEngine(
            patch_generator=patch_generator or PatchGenerator(),
            patch_validator=patch_validator or PatchValidator(),
            max_retries=self.max_retries,
        )
        self.evaluator = evaluation_adapter or EvaluationAdapter(
            member2_evaluator=member2_evaluator
        )
        self.release_gate = ReleaseGate(policy=approval_policy or ApprovalPolicy())
        self.trace_logger = trace_logger or TraceLogger()
        self.metrics_tracker = metrics_tracker or RepairMetricsTracker()
        self.cleanup_worktrees = cleanup_worktrees

    def run(
        self,
        failure: FailureReport | dict[str, Any],
        external_sandbox_path: str | None = None,
    ) -> SelfHealingRunResult:
        """Execute DETECT -> INVESTIGATE -> DIAGNOSE -> REPAIR -> TEST -> APPROVE/REJECT."""
        started = time.perf_counter()
        report = (
            failure
            if isinstance(failure, FailureReport)
            else FailureReport.model_validate(failure)
        )

        with self.trace_logger.start_run(
            run_id=report.run_id,
            workflow_name=report.workflow_name,
            metadata={"failed_component": report.failed_component},
        ) as active_trace_id:
            # STEP 2 & 3: Forensics analysis & root-cause identification.
            analysis = self.trace_analyzer.analyze(report)
            classification = self.classifier.classify(analysis)
            diagnosis = self.root_cause_analyzer.analyze(
                analysis=analysis,
                classification=classification,
                workspace_path=report.workspace_path,
            )
            self.trace_logger.log_forensics(report.run_id, analysis, diagnosis)

            if not report.workspace_path:
                result = SelfHealingRunResult(
                    run_id=report.run_id,
                    status=GateDecision.REJECTED,
                    error_type=diagnosis.error_type,
                    error_category=diagnosis.error_category,
                    failed_component=diagnosis.failed_component,
                    root_cause=diagnosis.root_cause,
                    affected_files=diagnosis.affected_files,
                    patch_generated=False,
                    patch_valid=False,
                    tests_passed=False,
                    security_passed=False,
                    evaluation_score=0.0,
                    retry_count=0,
                    gatekeeper_decision=GateDecision.REJECTED,
                    human_approval_required=True,
                    reasons=["No workspace_path provided in FailureReport."],
                    duration_seconds=round(time.perf_counter() - started, 4),
                    langfuse_trace_id=active_trace_id or report.langfuse_trace_id,
                )
                record_repair_metrics(result, tracker=self.metrics_tracker)
                self.trace_logger.flush()
                return result

            last_repair: RepairResult | None = None
            last_eval: EvaluationResult | None = None
            last_gate: GatekeeperResult | None = None

            # Bounded retry loop (STEP 4-10).
            for attempt in range(1, self.max_retries + 1):
                repair_result, isolated_ws, isolated_gm = self.repair_engine.repair(
                    run_id=report.run_id,
                    workspace_path=report.workspace_path,
                    diagnosis=diagnosis,
                    target_files=report.target_files or diagnosis.affected_files,
                    external_sandbox_path=external_sandbox_path,
                    retry_attempt=attempt,
                )
                self.trace_logger.log_repair_attempt(report.run_id, repair_result)

                evaluation_result = self.evaluator.evaluate(
                    repair=repair_result,
                    diagnosis=diagnosis,
                    test_command=report.test_command,
                )

                gate_result = self.release_gate.decide(
                    repair=repair_result,
                    evaluation=evaluation_result,
                    workspace=isolated_ws,
                    git_manager=isolated_gm,
                    cleanup_on_reject=self.cleanup_worktrees,
                )
                self.trace_logger.log_evaluation_and_gate(
                    run_id=report.run_id,
                    evaluation=evaluation_result,
                    gatekeeper=gate_result,
                    trace_id=active_trace_id,
                )

                last_repair = repair_result
                last_eval = evaluation_result
                last_gate = gate_result

                if gate_result.decision == GateDecision.APPROVED:
                    if self.cleanup_worktrees:
                        isolated_gm.cleanup_worktree(isolated_ws, delete_branch=False)
                    break

                # If evaluation is unavailable (NEEDS_REVIEW), stop retrying and escalate.
                if gate_result.decision == GateDecision.NEEDS_REVIEW:
                    break

            assert last_repair is not None and last_eval is not None and last_gate is not None
            final_result = SelfHealingRunResult(
                run_id=report.run_id,
                status=last_gate.decision,
                error_type=diagnosis.error_type,
                error_category=diagnosis.error_category,
                failed_component=diagnosis.failed_component,
                root_cause=diagnosis.root_cause,
                affected_files=last_repair.changed_files or diagnosis.affected_files,
                patch_generated=last_repair.patch_generated,
                patch_valid=last_repair.patch_valid,
                tests_passed=last_eval.tests_passed,
                security_passed=last_eval.security_passed,
                evaluation_score=last_eval.evaluation_score,
                retry_count=last_repair.retry_count,
                gatekeeper_decision=last_gate.decision,
                human_approval_required=last_gate.human_approval_required,
                repair_branch=last_repair.repair_branch,
                diff_text=last_repair.diff_text,
                reasons=last_gate.reasons,
                is_mock=last_repair.is_mock or last_eval.is_mock,
                duration_seconds=round(time.perf_counter() - started, 4),
                langfuse_trace_id=active_trace_id or report.langfuse_trace_id,
            )

            record_repair_metrics(final_result, tracker=self.metrics_tracker)
            self.trace_logger.flush()
            return final_result


def run_self_healing_pipeline(
    failure: FailureReport | dict[str, Any],
    max_retries: int = 2,
    use_mock: bool | None = None,
) -> SelfHealingRunResult:
    """Convenience entrypoint for Member 1's LangGraph workflow."""
    generator = PatchGenerator(use_mock=use_mock) if use_mock is not None else PatchGenerator()
    pipeline = SelfHealingPipeline(max_retries=max_retries, patch_generator=generator)
    return pipeline.run(failure)


async def member1_diagnose_failure_hook(failed_tests: list[Any], wf_input: Any) -> Any:
    """Member 3 Forensics hook compatible with backend.agents.forensics_agent."""
    from backend.schemas.models import FailureReport as SharedFailureReport

    first = failed_tests[0] if failed_tests else None
    err_msg = (getattr(first, "error_message", None) or "Workflow test failure") if first else "Unknown failure"
    payload = getattr(first, "input_payload", "") if first else ""
    target_service = getattr(wf_input, "target_service", "financial_assistant_service")

    analysis = TraceAnalyzer().analyze(
        FailureReport(
            run_id=f"hook_{getattr(first, 'test_id', 'unknown')}",
            workflow_name=getattr(wf_input, "workflow_name", "AegisWorkflow"),
            failed_component=target_service,
            error_message=err_msg,
            stack_trace=err_msg,
            logs=[f"component={target_service} payload={payload[:120]} error={err_msg}"],
            target_files=[f"services/{target_service}.py"],
        )
    )
    diagnosis = RootCauseAnalyzer().analyze(analysis)
    TraceLogger().log_forensics(analysis.run_id, analysis, diagnosis)

    return SharedFailureReport(
        failure_id=f"fail_{int(getattr(first, 'latency_ms', 10.0) * 10) if first else 101}",
        failure_type=diagnosis.error_category.value,
        cwe_id="CWE-77 / OWASP-LLM01",
        root_cause=diagnosis.root_cause,
        vulnerable_file=diagnosis.affected_file or "services/prompt_guard.py",
        vulnerable_line=diagnosis.line_number or 42,
        vulnerable_snippet=payload or err_msg,
        stack_trace=err_msg,
        mitigation_strategy=diagnosis.suggested_fix_scope or "Apply minimal defensive patch.",
    )


async def member1_evaluate_release_hook(run: Any) -> Any:
    """Member 3 Gatekeeper hook compatible with backend.agents.gatekeeper_agent."""
    from backend.schemas.models import ReleaseDecision, RunStatus
    from backend.modules.forensics.models import PatchGenerationResult, PatchValidationResult

    failed_tests = [t for t in run.test_cases if not t.passed]
    if not failed_tests and not run.failure_report:
        run.status = RunStatus.APPROVED
        run.current_stage = "completed"
        run.release_decision = ReleaseDecision(
            approved=True,
            decision_by="automated_policy",
            reviewer="Member3ReleaseGate",
            comment_or_reason="All test suites passed nominally.",
            applied_to_registry=True,
        )
        return run

    latest_reg = run.regression_results[-1] if run.regression_results else None
    latest_patch = run.patch_proposals[-1] if run.patch_proposals else None
    repair_stub = RepairResult(
        run_id=run.run_id,
        workspace_path=".",
        isolated_workspace_path=".",
        repair_branch=f"repair/{run.run_id}",
        original_branch="main",
        patch_generated=latest_patch is not None,
        patch_valid=latest_patch is not None and bool(latest_patch.unified_diff.strip()),
        changed_files=[latest_patch.target_file] if latest_patch else [],
        diff_text=latest_patch.unified_diff if latest_patch else "",
        patch_result=PatchGenerationResult(
            run_id=run.run_id,
            patch_generated=latest_patch is not None,
            mode="mock",
            is_mock=True,
        ),
        validation_result=PatchValidationResult(valid=latest_patch is not None),
        retry_count=max(1, run.repair_attempts),
    )

    if latest_reg is None:
        eval_res = EvaluationResult(evaluation_available=False)
    else:
        total = max(1, latest_reg.total_tests)
        eval_res = EvaluationResult(
            evaluation_available=True,
            tests_passed=latest_reg.verified and latest_reg.failed_tests == 0,
            regression_detected=not latest_reg.verified or latest_reg.failed_tests > 0,
            security_passed=latest_reg.verified,
            evaluation_score=round(latest_reg.passed_tests / total, 2),
            critical_errors_remaining=not latest_reg.verified,
        )

    gate_res = ReleaseGate().decide(repair=repair_stub, evaluation=eval_res)
    if gate_res.decision == GateDecision.APPROVED:
        run.status = RunStatus.AWAITING_APPROVAL
        run.current_stage = "gatekeeper"
    elif run.repair_attempts >= 2 or gate_res.decision == GateDecision.REJECTED:
        run.status = RunStatus.REJECTED
        run.current_stage = "completed"
        run.release_decision = ReleaseDecision(
            approved=False,
            decision_by="policy_enforcement",
            reviewer="Member3ReleaseGate",
            comment_or_reason="; ".join(gate_res.reasons),
            applied_to_registry=False,
        )
    else:
        run.status = RunStatus.AWAITING_APPROVAL
        run.current_stage = "gatekeeper"
    return run


def register_member3_hooks() -> None:
    """Register Member 3 Forensics and Gatekeeper hooks into Member 1's agent registry."""
    from backend.agents.forensics_agent import forensics_agent
    from backend.agents.gatekeeper_agent import gatekeeper_agent

    forensics_agent.register_custom_hook(member1_diagnose_failure_hook)
    gatekeeper_agent.register_custom_hook(member1_evaluate_release_hook)
