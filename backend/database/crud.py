"""
CRUD Operations for MySQL & SQLite Relational Models.
"""
from typing import List, Optional, Dict, Any
from datetime import datetime
from sqlalchemy.orm import Session
from backend.database.models import (
    WorkflowRun, ExecutionTraceDB, FailureDB, TestResultDB,
    PatchHistoryDB, RepairAttemptDB, GatekeeperDecisionDB
)
from backend.database.schemas import (
    WorkflowRunCreate, ExecutionTraceCreate, FailureCreate, TestResultCreate,
    PatchHistoryCreate, RepairAttemptCreate, GatekeeperDecisionCreate
)

class DatabaseCRUD:
    @staticmethod
    def create_workflow_run(db: Session, run_in: WorkflowRunCreate) -> WorkflowRun:
        run = WorkflowRun(
            run_id=run_in.run_id,
            project_id=run_in.project_id,
            workflow_status=run_in.workflow_status,
            started_at=run_in.started_at,
            total_duration=run_in.total_duration,
            final_result=run_in.final_result
        )
        db.add(run)
        db.commit()
        db.refresh(run)
        return run

    @staticmethod
    def update_workflow_status(db: Session, run_id: str, status: str, final_result: Optional[str] = None) -> Optional[WorkflowRun]:
        run = db.query(WorkflowRun).filter_by(run_id=run_id).first()
        if run:
            run.workflow_status = status
            if final_result:
                run.final_result = final_result
            if status in ["APPROVED", "REJECTED", "COMPLETED", "FAILED"]:
                run.completed_at = datetime.utcnow().isoformat() + "Z"
            db.commit()
            db.refresh(run)
        return run

    @staticmethod
    def record_trace(db: Session, trace_in: ExecutionTraceCreate) -> ExecutionTraceDB:
        trace = ExecutionTraceDB(
            run_id=trace_in.run_id,
            agent_name=trace_in.agent_name,
            event_type=trace_in.event_type,
            input_summary=trace_in.input_summary,
            output_summary=trace_in.output_summary,
            status=trace_in.status,
            execution_time=trace_in.execution_time
        )
        db.add(trace)
        db.commit()
        db.refresh(trace)
        return trace

    @staticmethod
    def record_failure(db: Session, fail_in: FailureCreate) -> FailureDB:
        fail = FailureDB(
            run_id=fail_in.run_id,
            error_type=fail_in.error_type,
            error_message=fail_in.error_message,
            stack_trace=fail_in.stack_trace,
            source_file=fail_in.source_file,
            line_number=fail_in.line_number,
            root_cause=fail_in.root_cause,
            severity=fail_in.severity
        )
        db.add(fail)
        db.commit()
        db.refresh(fail)
        return fail

    @staticmethod
    def record_test_result(db: Session, test_in: TestResultCreate) -> TestResultDB:
        t = TestResultDB(
            run_id=test_in.run_id,
            test_name=test_in.test_name,
            test_type=test_in.test_type,
            status=test_in.status,
            error_message=test_in.error_message,
            execution_time=test_in.execution_time
        )
        db.add(t)
        db.commit()
        db.refresh(t)
        return t

    @staticmethod
    def record_patch(db: Session, patch_in: PatchHistoryCreate) -> PatchHistoryDB:
        p = PatchHistoryDB(
            run_id=patch_in.run_id,
            failure_id=patch_in.failure_id,
            patch_id=patch_in.patch_id,
            description=patch_in.description,
            changed_files=patch_in.changed_files,
            patch_reference=patch_in.patch_reference,
            validation_status=patch_in.validation_status
        )
        db.add(p)
        db.commit()
        db.refresh(p)
        return p

    @staticmethod
    def record_repair_attempt(db: Session, rep_in: RepairAttemptCreate) -> RepairAttemptDB:
        rep = RepairAttemptDB(
            run_id=rep_in.run_id,
            failure_id=rep_in.failure_id,
            patch_id=rep_in.patch_id,
            attempt_number=rep_in.attempt_number,
            repair_description=rep_in.repair_description,
            test_status=rep_in.test_status,
            security_status=rep_in.security_status,
            repair_status=rep_in.repair_status
        )
        db.add(rep)
        db.commit()
        db.refresh(rep)
        return rep

    @staticmethod
    def record_gatekeeper_decision(db: Session, dec_in: GatekeeperDecisionCreate) -> GatekeeperDecisionDB:
        dec = GatekeeperDecisionDB(
            run_id=dec_in.run_id,
            repair_attempt_id=dec_in.repair_attempt_id,
            decision=dec_in.decision,
            reason=dec_in.reason,
            approved_by=dec_in.approved_by
        )
        db.add(dec)
        db.commit()
        db.refresh(dec)
        return dec

    @staticmethod
    def get_workflow_run(db: Session, run_id: str) -> Optional[WorkflowRun]:
        return db.query(WorkflowRun).filter_by(run_id=run_id).first()

    @staticmethod
    def get_workflow_history(db: Session, limit: int = 50, skip: int = 0) -> List[WorkflowRun]:
        return db.query(WorkflowRun).order_by(WorkflowRun.id.desc()).offset(skip).limit(limit).all()

    @staticmethod
    def compare_repair_attempts(db: Session, run_id: str) -> List[Dict[str, Any]]:
        attempts = db.query(RepairAttemptDB).filter_by(run_id=run_id).order_by(RepairAttemptDB.attempt_number).all()
        return [
            {
                "attempt_number": a.attempt_number,
                "patch_id": a.patch_id,
                "test_status": a.test_status,
                "security_status": a.security_status,
                "repair_status": a.repair_status,
                "created_at": a.created_at
            }
            for a in attempts
        ]

    @staticmethod
    def calculate_repair_success_rate(db: Session) -> Dict[str, Any]:
        total_runs = db.query(WorkflowRun).count()
        successful = db.query(WorkflowRun).filter(WorkflowRun.workflow_status.in_(["APPROVED", "COMPLETED"])).count()
        rate = round(successful / total_runs, 3) if total_runs > 0 else 1.0
        return {
            "total_runs": total_runs,
            "successful_runs": successful,
            "success_rate": rate
        }

crud = DatabaseCRUD()
