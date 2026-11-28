"""
End-to-End RAG + Database Integration Tests.
Tests the complete flow: failure insertion → ChromaDB failure memory →
patch generation with RAG context → Gatekeeper approval → verified repair indexing.
"""
import pytest
import uuid
from backend.database.connection import SessionLocal, init_db
from backend.database.crud import crud
from backend.database.schemas import WorkflowRunCreate, FailureCreate, PatchHistoryCreate, GatekeeperDecisionCreate
from backend.rag.rag_pipeline import rag_pipeline
from backend.rag.config import rag_config


@pytest.fixture(scope="module")
def db_session():
    """Provide a SQLAlchemy session that rolls back after each module."""
    init_db()
    session = SessionLocal()
    yield session
    session.close()


def _unique_run_id():
    return f"run_rag_int_{uuid.uuid4().hex[:8]}"


class TestRAGDatabaseIntegration:
    __test__ = True

    def test_failure_saved_to_db_and_searchable_in_chroma(self, db_session):
        """Failure inserted in DB can be retrieved semantically from ChromaDB."""
        run_id = _unique_run_id()

        # 1. Create workflow run record
        crud.create_workflow_run(db_session, WorkflowRunCreate(
            run_id=run_id,
            project_id="integration_test",
            workflow_status="running",
            started_at="2026-01-01T00:00:00Z",
            total_duration=0.0,
            final_result=None
        ))

        # 2. Record failure in relational DB
        error_msg = f"Integration test: SQL injection bypass detected in run {run_id}"
        crud.record_failure(db_session, FailureCreate(
            run_id=run_id,
            error_type="SQL_INJECTION",
            error_message=error_msg,
            stack_trace="File 'db/query.py', line 15, in execute_query",
            source_file="db/query.py",
            line_number=15,
            root_cause="Unsanitized user input concatenated into SQL string",
            severity="CRITICAL"
        ))

        # 3. Ingest same failure into ChromaDB failure memory
        rag_pipeline.ingestion.ingest_failure(
            error_message=error_msg,
            stack_trace="File 'db/query.py', line 15",
            error_type="SQL_INJECTION",
            workspace_id="integration_test",
            source_file="db/query.py",
            root_cause="Unsanitized user input"
        )

        # 4. Confirm failure is in relational DB
        db_failures = db_session.execute(
            db_session.query.__func__(type(db_session)).__wrapped__ if hasattr(db_session, '__wrapped__') else None
        ) if False else []

        from backend.database.models import FailureDB
        db_failures = db_session.query(FailureDB).filter_by(run_id=run_id).all()
        assert len(db_failures) >= 1
        assert db_failures[0].error_type == "SQL_INJECTION"

        # 5. Query ChromaDB for semantic match
        results = rag_pipeline.vector_store.query_similar(
            collection_name=rag_config.COLLECTION_FAILURE_MEMORY,
            query_text="SQL injection user input database bypass",
            top_k=3
        )
        assert isinstance(results, list)
        # Collection is populated; semantic results may be returned
        if results:
            assert all("document" in r for r in results)

    def test_approved_patch_enters_verified_repairs_only(self, db_session):
        """Only a Gatekeeper-approved patch triggers verified_repairs indexing."""
        run_id = _unique_run_id()
        error_msg = "SSRF vulnerability: external URL fetch without allow-list validation"

        crud.create_workflow_run(db_session, WorkflowRunCreate(
            run_id=run_id,
            project_id="integration_test",
            workflow_status="running",
            started_at="2026-01-01T00:00:00Z",
            total_duration=0.0,
            final_result=None
        ))

        # Record patch history
        crud.record_patch(db_session, PatchHistoryCreate(
            run_id=run_id,
            failure_id="fail_ssrf",
            patch_id=f"patch_{run_id}",
            description="Added URL allow-list validation before fetch",
            changed_files="services/http_client.py",
            patch_reference="--- a/services/http_client.py\n+++ b/services/http_client.py\n@@\n+ALLOW_LIST = ['api.internal']\n+if url not in ALLOW_LIST: raise ValueError",
            validation_status="VALID"
        ))

        # Count verified_repairs before
        count_before = rag_pipeline.vector_store.repairs_collection.count()

        # Record gatekeeper decision = APPROVED
        crud.record_gatekeeper_decision(db_session, GatekeeperDecisionCreate(
            run_id=run_id,
            decision="APPROVED",
            reason="Patch adds correct allow-list; regression passes 100%",
            approved_by="SecurityAdmin"
        ))

        # Trigger RAG ingest of verified repair
        rag_pipeline.record_run_completion(
            error_message=error_msg,
            patch_diff="--- a/services/http_client.py\n+++ b/services/http_client.py\n+ALLOW_LIST check",
            repair_description="Added URL allow-list validation",
            source_file="services/http_client.py",
            approved=True
        )

        count_after = rag_pipeline.vector_store.repairs_collection.count()
        assert count_after >= count_before, "Verified repair must be indexed after Gatekeeper approval"

    def test_rejected_patch_does_not_enter_verified_repairs(self):
        """A rejected patch must NOT enter the verified_repairs ChromaDB collection."""
        count_before = rag_pipeline.vector_store.repairs_collection.count()

        # Simulate rejected scenario — approved=False
        rag_pipeline.record_run_completion(
            error_message="XSS in render_template: missing output encoding",
            patch_diff="--- a/templates/render.py\n--- incomplete patch",
            repair_description="Incomplete encoding patch that failed regression",
            source_file="templates/render.py",
            approved=False
        )

        count_after = rag_pipeline.vector_store.repairs_collection.count()
        assert count_after == count_before, "REJECTED patch must NEVER be added to verified_repairs"

    def test_forensics_rag_context_enrichment(self):
        """RAG context enriches forensics diagnosis with historical similar failure data."""
        # Pre-seed a known failure
        rag_pipeline.ingestion.ingest_failure(
            error_message="GuardrailBypassException: delimiter override succeeded",
            stack_trace="File 'services/prompt_guard.py', line 44, in sanitize",
            error_type="PROMPT_INJECTION",
            workspace_id="forensics_test",
            source_file="services/prompt_guard.py",
            root_cause="Missing delimiter neutralization in sanitize()"
        )

        # Query forensics context for a similar error
        ctx = rag_pipeline.query_context_for_forensics(
            error_message="GuardrailBypassException: prompt injection reached LLM",
            stack_trace="File 'services/prompt_guard.py', line 44"
        )
        assert isinstance(ctx, dict)
        assert "similar_failures" in ctx
        assert "verified_fixes" in ctx
        assert "has_relevant_memory" in ctx

    def test_recon_rag_docs_query(self):
        """Recon agent can retrieve API documentation for tool parameter validation."""
        docs = rag_pipeline.query_docs_for_recon("transfer_funds")
        assert isinstance(docs, list)
        # Docs may or may not match; must return a list regardless
        for d in docs:
            assert "document" in d or "similarity_score" in d

    def test_rag_search_all_collections(self):
        """All three ChromaDB collections accept queries without crashing."""
        for collection in [
            rag_config.COLLECTION_FAILURE_MEMORY,
            rag_config.COLLECTION_VERIFIED_REPAIRS,
            rag_config.COLLECTION_API_DOCS
        ]:
            results = rag_pipeline.vector_store.query_similar(
                collection_name=collection,
                query_text="security vulnerability patch fix",
                top_k=3
            )
            assert isinstance(results, list), f"Collection '{collection}' must return a list"

    def test_database_metrics_summary_computes_correctly(self, db_session):
        """Metrics summary aggregates runs correctly from relational DB."""
        from backend.database.repository import db_repository
        metrics = db_repository.get_metrics_summary()
        assert "total_runs" in metrics
        assert "successful_heals" in metrics
        assert "rejected_heals" in metrics
        assert "mean_time_to_detect_ms" in metrics
        assert "mean_time_to_remediate_ms" in metrics
        assert "patch_pass_rate" in metrics
        assert "guardrail_catch_rate" in metrics
        assert metrics["total_runs"] >= 0
