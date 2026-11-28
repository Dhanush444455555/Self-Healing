"""
All 7 Required Relational Database Tables for Aegis-Agent:
A. workflow_runs
B. execution_traces
C. failures
D. test_results
E. patch_history
F. repair_attempts
G. gatekeeper_decisions
"""
from sqlalchemy import Column, String, Integer, Float, Text, Boolean, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from datetime import datetime
from backend.database.connection import Base

class WorkflowRun(Base):
    __tablename__ = "workflow_runs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    run_id = Column(String(64), unique=True, index=True, nullable=False)
    project_id = Column(String(64), default="default_project")
    workflow_status = Column(String(32), default="running")
    started_at = Column(String(64), default=lambda: datetime.utcnow().isoformat() + "Z")
    completed_at = Column(String(64), nullable=True)
    total_duration = Column(Float, default=0.0)
    final_result = Column(Text, nullable=True)

    # Relationships
    traces = relationship("ExecutionTraceDB", back_populates="run", cascade="all, delete-orphan")
    failures = relationship("FailureDB", back_populates="run", cascade="all, delete-orphan")
    tests = relationship("TestResultDB", back_populates="run", cascade="all, delete-orphan")
    patches = relationship("PatchHistoryDB", back_populates="run", cascade="all, delete-orphan")
    repairs = relationship("RepairAttemptDB", back_populates="run", cascade="all, delete-orphan")
    decisions = relationship("GatekeeperDecisionDB", back_populates="run", cascade="all, delete-orphan")

class ExecutionTraceDB(Base):
    __tablename__ = "execution_traces"

    id = Column(Integer, primary_key=True, autoincrement=True)
    run_id = Column(String(64), ForeignKey("workflow_runs.run_id"), index=True, nullable=False)
    agent_name = Column(String(64), nullable=False)
    event_type = Column(String(64), nullable=False)
    input_summary = Column(Text, nullable=True)
    output_summary = Column(Text, nullable=True)
    status = Column(String(32), default="completed")
    execution_time = Column(Float, default=0.0)
    timestamp = Column(String(64), default=lambda: datetime.utcnow().isoformat() + "Z")

    run = relationship("WorkflowRun", back_populates="traces")

class FailureDB(Base):
    __tablename__ = "failures"

    id = Column(Integer, primary_key=True, autoincrement=True)
    run_id = Column(String(64), ForeignKey("workflow_runs.run_id"), index=True, nullable=False)
    error_type = Column(String(128), nullable=False)
    error_message = Column(Text, nullable=False)
    stack_trace = Column(Text, nullable=True)
    source_file = Column(String(256), nullable=True)
    line_number = Column(Integer, default=0)
    root_cause = Column(Text, nullable=True)
    severity = Column(String(32), default="HIGH")
    created_at = Column(String(64), default=lambda: datetime.utcnow().isoformat() + "Z")

    run = relationship("WorkflowRun", back_populates="failures")

class TestResultDB(Base):
    __tablename__ = "test_results"

    id = Column(Integer, primary_key=True, autoincrement=True)
    run_id = Column(String(64), ForeignKey("workflow_runs.run_id"), index=True, nullable=False)
    test_name = Column(String(256), nullable=False)
    test_type = Column(String(64), default="adversarial")
    status = Column(String(32), default="PASSED")
    error_message = Column(Text, nullable=True)
    execution_time = Column(Float, default=0.0)
    created_at = Column(String(64), default=lambda: datetime.utcnow().isoformat() + "Z")

    run = relationship("WorkflowRun", back_populates="tests")

class PatchHistoryDB(Base):
    __tablename__ = "patch_history"

    id = Column(Integer, primary_key=True, autoincrement=True)
    run_id = Column(String(64), ForeignKey("workflow_runs.run_id"), index=True, nullable=False)
    failure_id = Column(String(64), nullable=True)
    patch_id = Column(String(64), index=True, nullable=False)
    description = Column(Text, nullable=True)
    changed_files = Column(Text, nullable=True)
    patch_reference = Column(Text, nullable=True)  # Unified diff or git hash
    validation_status = Column(String(32), default="VALID")
    created_at = Column(String(64), default=lambda: datetime.utcnow().isoformat() + "Z")

    run = relationship("WorkflowRun", back_populates="patches")

class RepairAttemptDB(Base):
    __tablename__ = "repair_attempts"

    id = Column(Integer, primary_key=True, autoincrement=True)
    run_id = Column(String(64), ForeignKey("workflow_runs.run_id"), index=True, nullable=False)
    failure_id = Column(String(64), nullable=True)
    patch_id = Column(String(64), nullable=True)
    attempt_number = Column(Integer, default=1)
    repair_description = Column(Text, nullable=True)
    test_status = Column(String(32), default="PASSED")
    security_status = Column(String(32), default="PASSED")
    repair_status = Column(String(32), default="VERIFIED_SUCCESS")
    created_at = Column(String(64), default=lambda: datetime.utcnow().isoformat() + "Z")

    run = relationship("WorkflowRun", back_populates="repairs")

class GatekeeperDecisionDB(Base):
    __tablename__ = "gatekeeper_decisions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    run_id = Column(String(64), ForeignKey("workflow_runs.run_id"), index=True, nullable=False)
    repair_attempt_id = Column(Integer, nullable=True)
    decision = Column(String(32), nullable=False)  # APPROVED, REJECTED, NEEDS_REVIEW
    reason = Column(Text, nullable=True)
    approved_by = Column(String(64), default="HumanOperator")
    created_at = Column(String(64), default=lambda: datetime.utcnow().isoformat() + "Z")

    run = relationship("WorkflowRun", back_populates="decisions")
