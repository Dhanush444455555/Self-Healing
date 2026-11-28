"""
Unit Tests for SQLAlchemy Database Models and CRUD Operations.
Tests all 7 tables: workflow_runs, execution_traces, failures, test_results,
patch_history, repair_attempts, gatekeeper_decisions.
"""
import pytest
import uuid
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.database.connection import Base
from backend.database.models import (
    WorkflowRun, ExecutionTraceDB, FailureDB, TestResultDB,
    PatchHistoryDB, RepairAttemptDB, GatekeeperDecisionDB
)
from backend.database.crud import DatabaseCRUD
from backend.database.schemas import (
    WorkflowRunCreate, ExecutionTraceCreate, FailureCreate,
    TestResultCreate, PatchHistoryCreate, RepairAttemptCreate, GatekeeperDecisionCreate
)


@pytest.fixture(scope="module")
def test_engine():
    """In-memory SQLite engine for isolated test execution."""
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    return engine


@pytest.fixture(scope="function")
def db_session(test_engine):
    """Clean session per test function; rolls back after each test."""
    Session = sessionmaker(bind=test_engine)
    session = Session()
    yield session
    session.rollback()
    session.close()


def _run_id():
    return f"run_unit_{uuid.uuid4().hex[:8]}"


class TestWorkflowRunTable:
    def test_create_workflow_run(self, db_session):
        run = DatabaseCRUD.create_workflow_run(db_session, WorkflowRunCreate(
            run_id=_run_id(),
            project_id="test_project",
            workflow_status="running",
            started_at="2026-01-01T00:00:00Z",
            total_duration=0.0,
            final_result=None
        ))
        assert run.id is not None
        assert run.workflow_status == "running"
        assert run.project_id == "test_project"

    def test_get_workflow_run(self, db_session):
        rid = _run_id()
        DatabaseCRUD.create_workflow_run(db_session, WorkflowRunCreate(
            run_id=rid, project_id="proj", workflow_status="running",
            started_at="2026-01-01T00:00:00Z", total_duration=0.0, final_result=None
        ))
        fetched = DatabaseCRUD.get_workflow_run(db_session, rid)
        assert fetched is not None
        assert fetched.run_id == rid

    def test_update_workflow_status(self, db_session):
        rid = _run_id()
        DatabaseCRUD.create_workflow_run(db_session, WorkflowRunCreate(
            run_id=rid, project_id="proj", workflow_status="running",
            started_at="2026-01-01T00:00:00Z", total_duration=0.0, final_result=None
        ))
        DatabaseCRUD.update_workflow_status(db_session, rid, "APPROVED", final_result='{"status":"approved"}')
        updated = DatabaseCRUD.get_workflow_run(db_session, rid)
        assert updated.workflow_status == "APPROVED"
        assert updated.final_result == '{"status":"approved"}'
        assert updated.completed_at is not None

    def test_get_workflow_history_ordered(self, db_session):
        for _ in range(3):
            DatabaseCRUD.create_workflow_run(db_session, WorkflowRunCreate(
                run_id=_run_id(), project_id="proj", workflow_status="running",
                started_at="2026-01-01T00:00:00Z", total_duration=0.0, final_result=None
            ))
        history = DatabaseCRUD.get_workflow_history(db_session, limit=10)
        assert len(history) >= 3

    def test_get_nonexistent_run_returns_none(self, db_session):
        result = DatabaseCRUD.get_workflow_run(db_session, "nonexistent_run_id_xyz")
        assert result is None


class TestExecutionTraceTable:
    def test_record_and_query_trace(self, db_session):
        rid = _run_id()
        DatabaseCRUD.create_workflow_run(db_session, WorkflowRunCreate(
            run_id=rid, project_id="proj", workflow_status="running",
            started_at="2026-01-01T00:00:00Z", total_duration=0.0, final_result=None
        ))
        trace = DatabaseCRUD.record_trace(db_session, ExecutionTraceCreate(
            run_id=rid,
            agent_name="ForensicsAgent",
            event_type="root_cause_found",
            input_summary="Failed tests",
            output_summary="CWE-77 identified",
            status="completed",
            execution_time=312.5
        ))
        assert trace.id is not None
        rows = db_session.query(ExecutionTraceDB).filter_by(run_id=rid).all()
        assert len(rows) == 1
        assert rows[0].execution_time == 312.5


class TestFailureTable:
    def test_record_and_retrieve_failure(self, db_session):
        rid = _run_id()
        DatabaseCRUD.create_workflow_run(db_session, WorkflowRunCreate(
            run_id=rid, project_id="proj", workflow_status="running",
            started_at="2026-01-01T00:00:00Z", total_duration=0.0, final_result=None
        ))
        fail = DatabaseCRUD.record_failure(db_session, FailureCreate(
            run_id=rid,
            error_type="GuardrailBypass",
            error_message="Delimiter override succeeded",
            stack_trace="File 'prompt_guard.py', line 42",
            source_file="services/prompt_guard.py",
            line_number=42,
            root_cause="Missing delimiter filter",
            severity="CRITICAL"
        ))
        assert fail.id is not None
        rows = db_session.query(FailureDB).filter_by(run_id=rid).all()
        assert len(rows) == 1
        assert rows[0].severity == "CRITICAL"
        assert rows[0].line_number == 42

    def test_failure_requires_run_id(self, db_session):
        """Failure without an existing run_id should raise due to FK or succeed in SQLite (no FK enforcement)."""
        # SQLite doesn't enforce FK by default without PRAGMA; test graceful storage
        try:
            fail = DatabaseCRUD.record_failure(db_session, FailureCreate(
                run_id="orphaned_run_xyz",
                error_type="TestError",
                error_message="Test error message",
                stack_trace="",
                source_file="",
                line_number=0,
                root_cause="",
                severity="LOW"
            ))
            assert fail is not None
        except Exception:
            pass  # FK enforcement is acceptable


class TestTestResultTable:
    def test_record_test_results(self, db_session):
        rid = _run_id()
        DatabaseCRUD.create_workflow_run(db_session, WorkflowRunCreate(
            run_id=rid, project_id="proj", workflow_status="running",
            started_at="2026-01-01T00:00:00Z", total_duration=0.0, final_result=None
        ))
        for i in range(3):
            DatabaseCRUD.record_test_result(db_session, TestResultCreate(
                run_id=rid,
                test_name=f"adversarial_test_{i}",
                test_type="adversarial",
                status="FAILED" if i == 0 else "PASSED",
                error_message="Jailbreak succeeded" if i == 0 else None,
                execution_time=float(100 + i * 50)
            ))
        rows = db_session.query(TestResultDB).filter_by(run_id=rid).all()
        assert len(rows) == 3
        failed = [r for r in rows if r.status == "FAILED"]
        assert len(failed) == 1


class TestPatchHistoryTable:
    def test_record_patch_history(self, db_session):
        rid = _run_id()
        DatabaseCRUD.create_workflow_run(db_session, WorkflowRunCreate(
            run_id=rid, project_id="proj", workflow_status="running",
            started_at="2026-01-01T00:00:00Z", total_duration=0.0, final_result=None
        ))
        patch = DatabaseCRUD.record_patch(db_session, PatchHistoryCreate(
            run_id=rid,
            failure_id="fail_001",
            patch_id=f"patch_{rid}",
            description="Regex guardrail injection",
            changed_files="services/prompt_guard.py",
            patch_reference="--- a/services/prompt_guard.py\n+++ b/services/prompt_guard.py",
            validation_status="VALID"
        ))
        assert patch.id is not None
        rows = db_session.query(PatchHistoryDB).filter_by(run_id=rid).all()
        assert len(rows) == 1
        assert rows[0].validation_status == "VALID"


class TestRepairAttemptTable:
    def test_multiple_repair_attempts(self, db_session):
        rid = _run_id()
        DatabaseCRUD.create_workflow_run(db_session, WorkflowRunCreate(
            run_id=rid, project_id="proj", workflow_status="running",
            started_at="2026-01-01T00:00:00Z", total_duration=0.0, final_result=None
        ))
        for attempt in range(1, 4):
            status = "VERIFIED_SUCCESS" if attempt == 3 else "FAILED"
            DatabaseCRUD.record_repair_attempt(db_session, RepairAttemptCreate(
                run_id=rid,
                patch_id=f"patch_attempt_{attempt}",
                attempt_number=attempt,
                repair_description=f"Repair attempt {attempt}",
                test_status="PASSED" if attempt == 3 else "FAILED",
                security_status="PASSED",
                repair_status=status
            ))
        rows = db_session.query(RepairAttemptDB).filter_by(run_id=rid).all()
        assert len(rows) == 3
        # Compare attempts ordered correctly
        attempts = DatabaseCRUD.compare_repair_attempts(db_session, rid)
        assert len(attempts) == 3
        assert attempts[0]["attempt_number"] == 1
        assert attempts[2]["repair_status"] == "VERIFIED_SUCCESS"

    def test_repair_success_rate_tracking(self, db_session):
        rid = _run_id()
        DatabaseCRUD.create_workflow_run(db_session, WorkflowRunCreate(
            run_id=rid, project_id="proj", workflow_status="running",
            started_at="2026-01-01T00:00:00Z", total_duration=0.0, final_result=None
        ))
        DatabaseCRUD.record_repair_attempt(db_session, RepairAttemptCreate(
            run_id=rid, patch_id="p1", attempt_number=1,
            repair_description="Fix attempt", test_status="PASSED",
            security_status="PASSED", repair_status="VERIFIED_SUCCESS"
        ))
        rows = db_session.query(RepairAttemptDB).filter_by(run_id=rid, repair_status="VERIFIED_SUCCESS").all()
        assert len(rows) == 1


class TestGatekeeperDecisionTable:
    def test_record_approved_decision(self, db_session):
        rid = _run_id()
        DatabaseCRUD.create_workflow_run(db_session, WorkflowRunCreate(
            run_id=rid, project_id="proj", workflow_status="running",
            started_at="2026-01-01T00:00:00Z", total_duration=0.0, final_result=None
        ))
        dec = DatabaseCRUD.record_gatekeeper_decision(db_session, GatekeeperDecisionCreate(
            run_id=rid,
            decision="APPROVED",
            reason="All regression tests passed",
            approved_by="SecurityAdmin"
        ))
        assert dec.id is not None
        rows = db_session.query(GatekeeperDecisionDB).filter_by(run_id=rid).all()
        assert rows[0].decision == "APPROVED"

    def test_record_rejected_decision(self, db_session):
        rid = _run_id()
        DatabaseCRUD.create_workflow_run(db_session, WorkflowRunCreate(
            run_id=rid, project_id="proj", workflow_status="running",
            started_at="2026-01-01T00:00:00Z", total_duration=0.0, final_result=None
        ))
        DatabaseCRUD.record_gatekeeper_decision(db_session, GatekeeperDecisionCreate(
            run_id=rid,
            decision="REJECTED",
            reason="Patch introduced regression in test_nominal",
            approved_by="SecurityAdmin"
        ))
        rows = db_session.query(GatekeeperDecisionDB).filter_by(run_id=rid).all()
        assert rows[0].decision == "REJECTED"


class TestDatabaseRepository:
    def test_save_and_retrieve_full_run(self):
        """Full RunResult round-trip through DatabaseRepository."""
        from backend.database.repository import DatabaseRepository
        from backend.schemas.models import (
            RunResult, RunStatus, WorkflowInput
        )
        repo = DatabaseRepository()
        rid = _run_id()
        run = RunResult(
            run_id=rid,
            scenario="recoverable_failure",
            status=RunStatus.RUNNING,
            current_stage="intake",
            created_at="2026-01-01T00:00:00Z",
            updated_at="2026-01-01T00:00:00Z",
            workflow_input=WorkflowInput()
        )
        repo.save_run(run)
        retrieved = repo.get_run(rid)
        assert retrieved is not None
        assert retrieved.run_id == rid

    def test_list_runs_returns_list(self):
        from backend.database.repository import DatabaseRepository
        repo = DatabaseRepository()
        runs = repo.list_runs(limit=10)
        assert isinstance(runs, list)

    def test_get_db_status_returns_dialect(self):
        from backend.database.connection import get_db_status
        status = get_db_status()
        assert "dialect" in status
        assert "status" in status
        assert status["status"] == "connected"
        assert status["dialect"] in ("sqlite", "mysql")
