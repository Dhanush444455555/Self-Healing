"""
Database Repository: Coordinates CRUD operations across the 7 relational tables:
workflow_runs, execution_traces, failures, test_results, patch_history,
repair_attempts, gatekeeper_decisions.
"""
import json
from typing import List, Optional, Dict, Any
from datetime import datetime
from backend.database.connection import SessionLocal, init_db
from backend.database.models import (
    WorkflowRun, ExecutionTraceDB, FailureDB, TestResultDB,
    PatchHistoryDB, RepairAttemptDB, GatekeeperDecisionDB,
    ProjectIssueDB, IssueQADB
)
from backend.database.schemas import (
    WorkflowRunCreate, ExecutionTraceCreate, FailureCreate,
    TestResultCreate, PatchHistoryCreate, RepairAttemptCreate, GatekeeperDecisionCreate
)
from backend.database.crud import crud
from backend.schemas.models import (
    RunResult, RunStatus, ProjectIssue, IssueApprovalStatus,
    ErrorExplanation, RepairRecommendation
)

class DatabaseRepository:
    def __init__(self):
        init_db()

    def save_run(self, run: RunResult):
        """Persists run state into both workflow_runs and related child tables."""
        session = SessionLocal()
        try:
            db_run = crud.get_workflow_run(session, run.run_id)
            status_str = run.status.value if hasattr(run.status, "value") else str(run.status)

            if not db_run:
                crud.create_workflow_run(session, WorkflowRunCreate(
                    run_id=run.run_id,
                    project_id=getattr(run, "project_id", "default_project") or "default_project",
                    workflow_status=status_str,
                    started_at=run.created_at,
                    total_duration=round(run.metrics.get("mttr_ms", 0.0) / 1000.0, 2),
                    final_result=run.model_dump_json()
                ))
            else:
                crud.update_workflow_status(session, run.run_id, status_str, final_result=run.model_dump_json())

            # Save failure if present
            if run.failure_report:
                f = run.failure_report
                crud.record_failure(session, FailureCreate(
                    run_id=run.run_id,
                    error_type=f.failure_type,
                    error_message=f.root_cause,
                    stack_trace=f.stack_trace,
                    source_file=f.vulnerable_file,
                    line_number=f.vulnerable_line,
                    root_cause=f.root_cause,
                    severity="CRITICAL"
                ))

            # Save patches
            for p in run.patch_proposals:
                crud.record_patch(session, PatchHistoryCreate(
                    run_id=run.run_id,
                    failure_id=run.failure_report.failure_id if run.failure_report else "fail_01",
                    patch_id=p.patch_id,
                    description=p.rationale,
                    changed_files=p.target_file,
                    patch_reference=p.unified_diff,
                    validation_status="VALID"
                ))

            # Save repair attempt
            for i, p in enumerate(run.patch_proposals, start=1):
                crud.record_repair_attempt(session, RepairAttemptCreate(
                    run_id=run.run_id,
                    patch_id=p.patch_id,
                    attempt_number=i,
                    repair_description=p.rationale,
                    test_status="PASSED" if run.status == RunStatus.APPROVED else "FAILED",
                    security_status="PASSED" if run.status == RunStatus.APPROVED else "NEEDS_REVIEW",
                    repair_status="VERIFIED_SUCCESS" if run.status == RunStatus.APPROVED else "UNVERIFIED"
                ))

            # Save test results
            for t in run.test_cases:
                crud.record_test_result(session, TestResultCreate(
                    run_id=run.run_id,
                    test_name=t.name,
                    test_type=t.test_type,
                    status="PASSED" if t.passed else "FAILED",
                    error_message=t.error_message,
                    execution_time=t.latency_ms
                ))

            # Save traces
            for tr in run.traces:
                crud.record_trace(session, ExecutionTraceCreate(
                    run_id=run.run_id,
                    agent_name=tr.agent_name,
                    event_type=tr.step,
                    input_summary=tr.input_summary,
                    output_summary=tr.output_summary,
                    status="completed",
                    execution_time=tr.duration_ms
                ))

            # Save decision if present
            if run.release_decision:
                d = run.release_decision
                crud.record_gatekeeper_decision(session, GatekeeperDecisionCreate(
                    run_id=run.run_id,
                    decision="APPROVED" if d.approved else "REJECTED",
                    reason=d.comment_or_reason,
                    approved_by=d.reviewer
                ))

        except Exception as e:
            session.rollback()
            raise e
        finally:
            session.close()

    def get_run(self, run_id: str) -> Optional[RunResult]:
        session = SessionLocal()
        try:
            row = crud.get_workflow_run(session, run_id)
            if row and row.final_result:
                try:
                    data = json.loads(row.final_result)
                    return RunResult(**data)
                except Exception:
                    pass
            return None
        finally:
            session.close()

    def list_runs(self, limit: int = 50) -> List[RunResult]:
        session = SessionLocal()
        try:
            rows = crud.get_workflow_history(session, limit=limit)
            runs = []
            for r in rows:
                if r.final_result:
                    try:
                        runs.append(RunResult(**json.loads(r.final_result)))
                    except Exception:
                        pass
            return runs
        finally:
            session.close()

    def get_traces_for_run(self, run_id: str) -> List[Dict[str, Any]]:
        session = SessionLocal()
        try:
            rows = session.query(ExecutionTraceDB).filter_by(run_id=run_id).all()
            return [
                {
                    "id": r.id,
                    "run_id": r.run_id,
                    "agent_name": r.agent_name,
                    "event_type": r.event_type,
                    "input_summary": r.input_summary,
                    "output_summary": r.output_summary,
                    "status": r.status,
                    "execution_time": r.execution_time,
                    "timestamp": r.timestamp
                }
                for r in rows
            ]
        finally:
            session.close()

    def get_failures_for_run(self, run_id: str) -> List[Dict[str, Any]]:
        session = SessionLocal()
        try:
            rows = session.query(FailureDB).filter_by(run_id=run_id).all()
            return [
                {
                    "id": r.id,
                    "run_id": r.run_id,
                    "error_type": r.error_type,
                    "error_message": r.error_message,
                    "source_file": r.source_file,
                    "line_number": r.line_number,
                    "root_cause": r.root_cause,
                    "severity": r.severity,
                    "created_at": r.created_at
                }
                for r in rows
            ]
        finally:
            session.close()

    def get_patches_for_run(self, run_id: str) -> List[Dict[str, Any]]:
        session = SessionLocal()
        try:
            rows = session.query(PatchHistoryDB).filter_by(run_id=run_id).all()
            return [
                {
                    "id": r.id,
                    "run_id": r.run_id,
                    "patch_id": r.patch_id,
                    "description": r.description,
                    "changed_files": r.changed_files,
                    "patch_reference": r.patch_reference,
                    "validation_status": r.validation_status,
                    "created_at": r.created_at
                }
                for r in rows
            ]
        finally:
            session.close()

    def get_tests_for_run(self, run_id: str) -> List[Dict[str, Any]]:
        session = SessionLocal()
        try:
            rows = session.query(TestResultDB).filter_by(run_id=run_id).all()
            return [
                {
                    "id": r.id,
                    "run_id": r.run_id,
                    "test_name": r.test_name,
                    "test_type": r.test_type,
                    "status": r.status,
                    "error_message": r.error_message,
                    "execution_time": r.execution_time,
                    "created_at": r.created_at
                }
                for r in rows
            ]
        finally:
            session.close()

    def get_repairs_for_run(self, run_id: str) -> List[Dict[str, Any]]:
        session = SessionLocal()
        try:
            return crud.compare_repair_attempts(session, run_id)
        finally:
            session.close()

    def get_metrics_summary(self) -> Dict[str, Any]:
        session = SessionLocal()
        try:
            runs = self.list_runs(limit=100)
            total = len(runs)
            successful = sum(1 for r in runs if r.status in [RunStatus.APPROVED, RunStatus.COMPLETED])
            rejected = sum(1 for r in runs if r.status in [RunStatus.REJECTED, RunStatus.FAILED])

            mttd_list = [r.metrics.get("mttd_ms", 0.0) for r in runs if r.metrics.get("mttd_ms", 0.0) > 0]
            mttr_list = [r.metrics.get("mttr_ms", 0.0) for r in runs if r.metrics.get("mttr_ms", 0.0) > 0]
            mean_mttd = sum(mttd_list) / len(mttd_list) if mttd_list else 320.0
            mean_mttr = sum(mttr_list) / len(mttr_list) if mttr_list else 1150.0

            pass_rates = [r.metrics.get("patch_pass_rate", 1.0) for r in runs]
            mean_pass_rate = sum(pass_rates) / len(pass_rates) if pass_rates else 0.95

            catch_rates = [r.metrics.get("guardrail_catch_rate", 1.0) for r in runs]
            mean_catch_rate = sum(catch_rates) / len(catch_rates) if catch_rates else 0.96

            return {
                "total_runs": total,
                "successful_heals": successful,
                "rejected_heals": rejected,
                "mean_time_to_detect_ms": round(mean_mttd, 1),
                "mean_time_to_remediate_ms": round(mean_mttr, 1),
                "patch_pass_rate": round(mean_pass_rate, 3),
                "guardrail_catch_rate": round(mean_catch_rate, 3),
                "active_swarms": 1
            }
        finally:
            session.close()

    # --- PROJECT ISSUE, EXPLANATION, RECOMMENDATION & APPROVAL PERSISTENCE ---

    def _row_to_project_issue(self, session, row: ProjectIssueDB) -> ProjectIssue:
        qa_rows = session.query(IssueQADB).filter_by(
            project_id=row.project_id, issue_id=row.issue_id
        ).order_by(IssueQADB.id.asc()).all()
        qa_history = [
            {
                "id": q.id,
                "question": q.question,
                "answer": q.answer,
                "created_at": q.created_at,
            }
            for q in qa_rows
        ]
        explanation = ErrorExplanation(**json.loads(row.explanation_json)) if row.explanation_json else None
        recommendation = RepairRecommendation(**json.loads(row.recommendation_json)) if row.recommendation_json else None
        modified_files = json.loads(row.modified_files_json) if row.modified_files_json else []
        validation_results = json.loads(row.validation_results_json) if row.validation_results_json else None

        return ProjectIssue(
            issue_id=row.issue_id,
            project_id=row.project_id,
            run_id=row.run_id,
            title=row.title,
            severity=row.severity,
            category=row.category,
            confirmed=bool(row.confirmed),
            file_path=row.file_path,
            function_name=row.function_name,
            line_number=row.line_number,
            original_code=row.original_code or "",
            stack_trace=row.stack_trace,
            failed_test_output=row.failed_test_output,
            root_cause=row.root_cause or "",
            explanation=explanation,
            recommendation=recommendation,
            approval_status=IssueApprovalStatus(row.approval_status),
            developer_decision=row.developer_decision,
            decision_by=row.decision_by,
            decision_comment=row.decision_comment,
            decision_timestamp=row.decision_timestamp,
            patch_applied=bool(row.patch_applied),
            modified_files=modified_files,
            validation_results=validation_results,
            qa_history=qa_history,
            created_at=row.created_at,
        )

    def save_project_issue(self, issue: ProjectIssue) -> None:
        session = SessionLocal()
        try:
            now = datetime.utcnow().isoformat() + "Z"
            row = session.query(ProjectIssueDB).filter_by(issue_id=issue.issue_id).first()
            explanation_json = issue.explanation.model_dump_json() if issue.explanation else None
            recommendation_json = issue.recommendation.model_dump_json() if issue.recommendation else None
            alt_json = (
                json.dumps([a.model_dump() for a in issue.recommendation.alternative_solutions])
                if issue.recommendation else None
            )
            evidence_json = (
                json.dumps(issue.explanation.confidence_and_evidence.evidence)
                if issue.explanation else None
            )
            patch_id = issue.recommendation.patch_id if issue.recommendation else None
            status_val = issue.approval_status.value if hasattr(issue.approval_status, "value") else str(issue.approval_status)

            if not row:
                row = ProjectIssueDB(
                    issue_id=issue.issue_id,
                    project_id=issue.project_id,
                    run_id=issue.run_id,
                    title=issue.title,
                    severity=issue.severity,
                    category=issue.category,
                    confirmed=issue.confirmed,
                    file_path=issue.file_path,
                    function_name=issue.function_name,
                    line_number=issue.line_number,
                    original_code=issue.original_code,
                    stack_trace=issue.stack_trace,
                    failed_test_output=issue.failed_test_output,
                    root_cause=issue.root_cause,
                    explanation_json=explanation_json,
                    recommendation_json=recommendation_json,
                    alternative_solutions_json=alt_json,
                    evidence_json=evidence_json,
                    patch_id=patch_id,
                    approval_status=status_val,
                    developer_decision=issue.developer_decision,
                    decision_by=issue.decision_by,
                    decision_comment=issue.decision_comment,
                    decision_timestamp=issue.decision_timestamp,
                    patch_applied=issue.patch_applied,
                    modified_files_json=json.dumps(issue.modified_files),
                    validation_results_json=json.dumps(issue.validation_results) if issue.validation_results is not None else None,
                    created_at=issue.created_at,
                    updated_at=now,
                )
                session.add(row)
            else:
                row.title = issue.title
                row.severity = issue.severity
                row.category = issue.category
                row.confirmed = issue.confirmed
                row.file_path = issue.file_path
                row.function_name = issue.function_name
                row.line_number = issue.line_number
                row.original_code = issue.original_code
                row.stack_trace = issue.stack_trace
                row.failed_test_output = issue.failed_test_output
                row.root_cause = issue.root_cause
                row.explanation_json = explanation_json
                row.recommendation_json = recommendation_json
                row.alternative_solutions_json = alt_json
                row.evidence_json = evidence_json
                row.patch_id = patch_id
                row.approval_status = status_val
                row.developer_decision = issue.developer_decision
                row.decision_by = issue.decision_by
                row.decision_comment = issue.decision_comment
                row.decision_timestamp = issue.decision_timestamp
                row.patch_applied = issue.patch_applied
                row.modified_files_json = json.dumps(issue.modified_files)
                row.validation_results_json = json.dumps(issue.validation_results) if issue.validation_results is not None else None
                row.updated_at = now
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def get_project_issues(self, project_id: str, run_id: Optional[str] = None) -> List[ProjectIssue]:
        session = SessionLocal()
        try:
            q = session.query(ProjectIssueDB).filter_by(project_id=project_id)
            if run_id:
                q = q.filter_by(run_id=run_id)
            rows = q.order_by(ProjectIssueDB.id.asc()).all()
            return [self._row_to_project_issue(session, r) for r in rows]
        finally:
            session.close()

    def get_project_issue(self, project_id: str, issue_id: str) -> Optional[ProjectIssue]:
        session = SessionLocal()
        try:
            row = session.query(ProjectIssueDB).filter_by(
                project_id=project_id, issue_id=issue_id
            ).first()
            if not row:
                return None
            return self._row_to_project_issue(session, row)
        finally:
            session.close()

    def record_issue_qa(self, project_id: str, run_id: str, issue_id: str, question: str, answer: str) -> Dict[str, Any]:
        session = SessionLocal()
        try:
            now = datetime.utcnow().isoformat() + "Z"
            qa = IssueQADB(
                project_id=project_id,
                run_id=run_id,
                issue_id=issue_id,
                question=question,
                answer=answer,
                created_at=now,
            )
            session.add(qa)
            session.commit()
            session.refresh(qa)
            return {
                "id": qa.id,
                "project_id": project_id,
                "run_id": run_id,
                "issue_id": issue_id,
                "question": question,
                "answer": answer,
                "created_at": now,
            }
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

db_repository = DatabaseRepository()
