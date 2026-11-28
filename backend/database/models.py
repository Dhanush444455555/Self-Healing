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


<<<<<<< HEAD
# ==============================================================================
# PROMPT LIBRARY & HALLUCINATION DETECTION DATABASE MODELS
# ==============================================================================

class PromptFolderDB(Base):
    __tablename__ = "prompt_folders"

    id = Column(Integer, primary_key=True, autoincrement=True)
    folder_id = Column(String(64), unique=True, index=True, nullable=False)
    folder_name = Column(String(128), nullable=False)
    description = Column(Text, nullable=True)
    created_at = Column(String(64), default=lambda: datetime.utcnow().isoformat() + "Z")

    prompts = relationship("PromptDB", back_populates="folder")


class PromptDB(Base):
    __tablename__ = "prompts"

    id = Column(Integer, primary_key=True, autoincrement=True)
    prompt_id = Column(String(64), unique=True, index=True, nullable=False)
    folder_id = Column(String(64), ForeignKey("prompt_folders.folder_id"), nullable=True, index=True)
    title = Column(String(256), nullable=False)
    content = Column(Text, nullable=False)
    description = Column(Text, nullable=True)
    category = Column(String(64), default="General Knowledge")
    target_model = Column(String(128), default="nvidia/nemotron-3.5-lightning-30b-a3b")
    reference_context = Column(Text, nullable=True)
    expected_answer = Column(Text, nullable=True)
    tags = Column(Text, default="[]")  # JSON encoded list of tags
    created_at = Column(String(64), default=lambda: datetime.utcnow().isoformat() + "Z")
    updated_at = Column(String(64), default=lambda: datetime.utcnow().isoformat() + "Z")
    last_executed_at = Column(String(64), nullable=True)
    execution_count = Column(Integer, default=0)

    folder = relationship("PromptFolderDB", back_populates="prompts")
    versions = relationship("PromptVersionDB", back_populates="prompt", cascade="all, delete-orphan")
    runs = relationship("HallucinationRunDB", back_populates="prompt")


class PromptVersionDB(Base):
    __tablename__ = "prompt_versions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    version_id = Column(String(64), unique=True, index=True, nullable=False)
    prompt_id = Column(String(64), ForeignKey("prompts.prompt_id"), index=True, nullable=False)
    version_number = Column(Integer, nullable=False)
    title = Column(String(256), nullable=False)
    content = Column(Text, nullable=False)
    description = Column(Text, nullable=True)
    reference_context = Column(Text, nullable=True)
    expected_answer = Column(Text, nullable=True)
    change_summary = Column(String(256), nullable=True)
    created_at = Column(String(64), default=lambda: datetime.utcnow().isoformat() + "Z")

    prompt = relationship("PromptDB", back_populates="versions")


class HallucinationRunDB(Base):
    __tablename__ = "hallucination_runs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    run_id = Column(String(64), unique=True, index=True, nullable=False)
    prompt_id = Column(String(64), ForeignKey("prompts.prompt_id"), nullable=True, index=True)
    prompt_version = Column(Integer, default=1)
    model_name = Column(String(128), default="nvidia/nemotron-3.5-lightning-30b-a3b")
    prompt_content = Column(Text, nullable=False)
    reference_context = Column(Text, nullable=True)
    expected_answer = Column(Text, nullable=True)
    generated_response = Column(Text, nullable=True)
    evaluation_status = Column(String(64), default="PENDING")  # SUPPORTED, HALLUCINATION_DETECTED, NEEDS_REVIEW, UNVERIFIABLE
    execution_status = Column(String(32), default="completed")  # running, completed, failed
    total_duration_ms = Column(Float, default=0.0)
    created_at = Column(String(64), default=lambda: datetime.utcnow().isoformat() + "Z")

    prompt = relationship("PromptDB", back_populates="runs")
    claims = relationship("HallucinationClaimDB", back_populates="run", cascade="all, delete-orphan")
    metrics = relationship("HallucinationMetricDB", back_populates="run", uselist=False, cascade="all, delete-orphan")


class HallucinationClaimDB(Base):
    __tablename__ = "hallucination_claims"

    id = Column(Integer, primary_key=True, autoincrement=True)
    claim_id = Column(String(64), unique=True, index=True, nullable=False)
    run_id = Column(String(64), ForeignKey("hallucination_runs.run_id"), index=True, nullable=False)
    claim_text = Column(Text, nullable=False)
    claim_type = Column(String(64), default="factual")  # factual, numerical, tool, citation
    classification = Column(String(32), nullable=False)  # SUPPORTED, CONTRADICTED, UNSUPPORTED, UNVERIFIABLE, NEEDS_REVIEW
    confidence = Column(Float, default=0.9)
    explanation = Column(Text, nullable=True)
    order_index = Column(Integer, default=0)

    run = relationship("HallucinationRunDB", back_populates="claims")
    evidence = relationship("ClaimEvidenceDB", back_populates="claim", cascade="all, delete-orphan")


class ClaimEvidenceDB(Base):
    __tablename__ = "claim_evidence"

    id = Column(Integer, primary_key=True, autoincrement=True)
    evidence_id = Column(String(64), unique=True, index=True, nullable=False)
    claim_id = Column(String(64), ForeignKey("hallucination_claims.claim_id"), index=True, nullable=False)
    source = Column(String(128), default="reference_context")  # reference_context, expected_answer, chroma_rag, external
    evidence_text = Column(Text, nullable=False)
    relevance = Column(Float, default=1.0)
    verification_status = Column(String(32), default="VERIFIED")  # VERIFIED, CONTRADICTORY, EXAGGERATED, FABRICATED_CITATION, NOT_FOUND

    claim = relationship("HallucinationClaimDB", back_populates="evidence")


class HallucinationMetricDB(Base):
    __tablename__ = "hallucination_metrics"

    id = Column(Integer, primary_key=True, autoincrement=True)
    metric_id = Column(String(64), unique=True, index=True, nullable=False)
    run_id = Column(String(64), ForeignKey("hallucination_runs.run_id"), index=True, nullable=False)
    total_claims = Column(Integer, default=0)
    supported_claims = Column(Integer, default=0)
    contradicted_claims = Column(Integer, default=0)
    unsupported_claims = Column(Integer, default=0)
    unverifiable_claims = Column(Integer, default=0)
    evidence_coverage = Column(Float, default=0.0)      # % of claims that have evidence evaluated
    support_rate = Column(Float, default=0.0)           # supported / total_claims
    contradiction_rate = Column(Float, default=0.0)     # contradicted / total_claims
    unsupported_rate = Column(Float, default=0.0)       # unsupported / total_claims

    run = relationship("HallucinationRunDB", back_populates="metrics")


class ModelComparisonDB(Base):
    __tablename__ = "model_comparisons"

    id = Column(Integer, primary_key=True, autoincrement=True)
    comparison_id = Column(String(64), unique=True, index=True, nullable=False)
    prompt_id = Column(String(64), ForeignKey("prompts.prompt_id"), nullable=True)
    created_at = Column(String(64), default=lambda: datetime.utcnow().isoformat() + "Z")
    comparison_status = Column(String(32), default="completed")  # running, completed, failed
    models_compared = Column(Text, default="[]")  # JSON array of model names
    run_ids = Column(Text, default="[]")          # JSON array of run_ids
    summary = Column(Text, nullable=True)
    winning_model = Column(String(128), nullable=True)

=======
class ProjectIssueDB(Base):
    __tablename__ = "project_issues"

    id = Column(Integer, primary_key=True, autoincrement=True)
    issue_id = Column(String(64), unique=True, index=True, nullable=False)
    project_id = Column(String(64), index=True, nullable=False)
    run_id = Column(String(64), index=True, nullable=False)
    title = Column(String(256), nullable=False)
    severity = Column(String(32), default="HIGH")
    category = Column(String(64), default="RuntimeError")
    confirmed = Column(Boolean, default=True)
    file_path = Column(String(256), nullable=False)
    function_name = Column(String(128), nullable=True)
    line_number = Column(Integer, nullable=True)
    original_code = Column(Text, default="")
    stack_trace = Column(Text, nullable=True)
    failed_test_output = Column(Text, nullable=True)
    root_cause = Column(Text, default="")
    explanation_json = Column(Text, nullable=True)
    recommendation_json = Column(Text, nullable=True)
    alternative_solutions_json = Column(Text, nullable=True)
    evidence_json = Column(Text, nullable=True)
    patch_id = Column(String(64), nullable=True)
    approval_status = Column(String(32), default="awaiting_approval")
    developer_decision = Column(String(32), nullable=True)
    decision_by = Column(String(64), nullable=True)
    decision_comment = Column(Text, nullable=True)
    decision_timestamp = Column(String(64), nullable=True)
    patch_applied = Column(Boolean, default=False)
    modified_files_json = Column(Text, nullable=True)
    validation_results_json = Column(Text, nullable=True)
    created_at = Column(String(64), default=lambda: datetime.utcnow().isoformat() + "Z")
    updated_at = Column(String(64), default=lambda: datetime.utcnow().isoformat() + "Z")


class IssueQADB(Base):
    __tablename__ = "issue_qa_history"

    id = Column(Integer, primary_key=True, autoincrement=True)
    project_id = Column(String(64), index=True, nullable=False)
    run_id = Column(String(64), index=True, nullable=False)
    issue_id = Column(String(64), index=True, nullable=False)
    question = Column(Text, nullable=False)
    answer = Column(Text, nullable=False)
    created_at = Column(String(64), default=lambda: datetime.utcnow().isoformat() + "Z")
>>>>>>> 1a0ff41 (feat: intelligent error explanation, dynamic repair, developer approval, fast analysis & dynamic ZIP export)
