"""
SQLAlchemy ORM models for persistent storage of Aegis-Agent:
- Runs
- Test results
- Failure reports
- Patch proposals
- Execution traces
- Logs
"""
from sqlalchemy import Column, String, Integer, Float, Text, Boolean, DateTime
from datetime import datetime
from backend.database.connection import Base

class RunModel(Base):
    __tablename__ = "runs"

    run_id = Column(String(64), primary_key=True, index=True)
    scenario = Column(String(64), nullable=False)
    status = Column(String(32), nullable=False, default="pending")
    current_stage = Column(String(32), nullable=False, default="intake")
    created_at = Column(String(64), default=lambda: datetime.utcnow().isoformat() + "Z")
    updated_at = Column(String(64), default=lambda: datetime.utcnow().isoformat() + "Z")
    completed_at = Column(String(64), nullable=True)
    repair_attempts = Column(Integer, default=0)
    data_json = Column(Text, nullable=True)
    metrics_json = Column(Text, nullable=True)

class FailureModel(Base):
    __tablename__ = "failure_reports"

    failure_id = Column(String(64), primary_key=True)
    run_id = Column(String(64), index=True)
    failure_type = Column(String(128))
    cwe_id = Column(String(64))
    root_cause = Column(Text)
    vulnerable_file = Column(String(256))
    vulnerable_line = Column(Integer)
    stack_trace = Column(Text)
    mitigation_strategy = Column(Text)

class PatchModel(Base):
    __tablename__ = "patch_proposals"

    patch_id = Column(String(64), primary_key=True)
    run_id = Column(String(64), index=True)
    attempt_number = Column(Integer, default=1)
    target_file = Column(String(256))
    unified_diff = Column(Text)
    rationale = Column(Text)
    confidence_score = Column(Float, default=0.95)

class TestResultModel(Base):
    __tablename__ = "test_results"

    id = Column(Integer, primary_key=True, autoincrement=True)
    run_id = Column(String(64), index=True)
    test_id = Column(String(64))
    name = Column(String(256))
    test_type = Column(String(64))
    passed = Column(Boolean, default=False)
    latency_ms = Column(Float, default=0.0)
    error_message = Column(Text, nullable=True)

class TraceModel(Base):
    __tablename__ = "traces"

    trace_id = Column(String(64), primary_key=True)
    run_id = Column(String(64), index=True)
    step = Column(String(64))
    agent_name = Column(String(64))
    input_summary = Column(Text)
    output_summary = Column(Text)
    duration_ms = Column(Float)
    timestamp = Column(String(64), default=lambda: datetime.utcnow().isoformat() + "Z")
