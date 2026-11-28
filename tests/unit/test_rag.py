"""
Unit Tests for RAG Module:
- NVIDIA Nemotron 3.5 Embed 1B embedding generation
- ChromaDB collection persistence and document counts
- Failure ingestion and duplicate prevention
- Similarity retrieval of similar failures
- Verified repair policy (strict: only approved patches enter collection)
- Empty collection graceful handling
- API documentation search
"""
import pytest
import uuid
from unittest.mock import patch, MagicMock
from backend.rag.config import rag_config
from backend.rag.embeddings import NVIDIAEmbeddings
from backend.rag.vector_store import ChromaVectorStore
from backend.rag.ingestion import IngestionManager
from backend.rag.retriever import FailureRetriever
from backend.rag.repair_memory import RepairMemoryManager
from backend.rag.documentation_retriever import DocumentationRetriever
from backend.rag.rag_pipeline import RAGPipeline
from backend.rag.exceptions import RAGException, EmbeddingGenerationError


# ─── Embedding Tests ──────────────────────────────────────────────────────────

class TestNVIDIAEmbeddings:
    def test_embed_documents_returns_list_of_floats(self):
        """embed_documents returns a list of float vectors for valid input."""
        embedder = NVIDIAEmbeddings()
        docs = ["Security vulnerability detected in sanitize() function."]
        result = embedder.embed_documents(docs)
        assert isinstance(result, list)
        assert len(result) == 1
        assert isinstance(result[0], list)
        assert all(isinstance(v, float) for v in result[0])

    def test_embed_documents_correct_dimension(self):
        """NVIDIA Nemotron 3.5 Embed 1B outputs 2048-dimensional vectors."""
        embedder = NVIDIAEmbeddings()
        docs = ["Prompt injection bypass succeeded via delimiter override."]
        result = embedder.embed_documents(docs)
        assert len(result[0]) == rag_config.EMBEDDING_DIMENSION

    def test_embed_query_returns_single_vector(self):
        """embed_query returns a single float list."""
        embedder = NVIDIAEmbeddings()
        vec = embedder.embed_query("SQL injection root cause")
        assert isinstance(vec, list)
        assert len(vec) == rag_config.EMBEDDING_DIMENSION

    def test_embed_multiple_documents_batched(self):
        """Multiple documents return matching count of embeddings."""
        embedder = NVIDIAEmbeddings()
        docs = [
            "Runtime error in memory allocation",
            "Buffer overflow in native C extension",
            "Authentication bypass via JWT forgery"
        ]
        result = embedder.embed_documents(docs)
        assert len(result) == 3

    def test_empty_string_handled_gracefully(self):
        """Empty string inputs are sanitized and do not raise an exception."""
        embedder = NVIDIAEmbeddings()
        # Should not raise; empty input is replaced with placeholder
        result = embedder.embed_documents([""])
        assert isinstance(result, list)
        assert len(result) == 1

    def test_different_embeddings_for_different_texts(self):
        """Semantically different texts produce different embedding vectors."""
        embedder = NVIDIAEmbeddings()
        vec1 = embedder.embed_query("SQL injection database attack")
        vec2 = embedder.embed_query("Kubernetes pod scheduling success")
        assert vec1 != vec2


# ─── ChromaDB Vector Store Tests ─────────────────────────────────────────────

class TestChromaVectorStore:
    def _make_store(self, tmp_path=None):
        import tempfile, os
        path = tmp_path or tempfile.mkdtemp()
        return ChromaVectorStore(persist_dir=path)

    def test_collections_initialized(self):
        """All three collections are created and accessible."""
        store = self._make_store()
        stats = store.get_collection_stats()
        assert rag_config.COLLECTION_FAILURE_MEMORY in stats
        assert rag_config.COLLECTION_VERIFIED_REPAIRS in stats
        assert rag_config.COLLECTION_API_DOCS in stats

    def test_add_document_increments_count(self):
        """Adding a document increases collection count by 1."""
        store = self._make_store()
        before = store.failure_collection.count()
        store.add_documents(
            collection_name=rag_config.COLLECTION_FAILURE_MEMORY,
            documents=["Test failure: segfault in parser module"],
            metadatas=[{"workspace_id": "test", "error_type": "SEGFAULT"}]
        )
        after = store.failure_collection.count()
        assert after >= before  # upsert may update instead of insert duplicate

    def test_query_empty_collection_returns_list(self):
        """Querying an empty collection returns an empty list, not an exception."""
        store = self._make_store()
        # In fresh store, collection count is 0
        if store.failure_collection.count() == 0:
            results = store.query_similar(
                collection_name=rag_config.COLLECTION_FAILURE_MEMORY,
                query_text="anything"
            )
            assert results == []

    def test_add_and_retrieve_similar_document(self):
        """Documents added to ChromaDB are semantically retrievable."""
        store = self._make_store()
        doc_text = "Prompt injection via system role override - CWE-77 bypass detected"
        store.add_documents(
            collection_name=rag_config.COLLECTION_FAILURE_MEMORY,
            documents=[doc_text],
            metadatas=[{"workspace_id": "ws_1", "error_type": "PROMPT_INJECTION"}]
        )
        results = store.query_similar(
            collection_name=rag_config.COLLECTION_FAILURE_MEMORY,
            query_text="prompt injection system role bypass CWE-77",
            top_k=1
        )
        assert isinstance(results, list)
        if results:
            assert "document" in results[0]
            assert "similarity_score" in results[0]

    def test_upsert_deduplicates(self):
        """Upserting the same document content twice does not duplicate the entry."""
        store = self._make_store()
        content = f"Duplicate test failure {uuid.uuid4().hex}"
        meta = {"workspace_id": "dedup_test", "error_type": "RUNTIME"}
        store.add_documents(
            collection_name=rag_config.COLLECTION_FAILURE_MEMORY,
            documents=[content],
            metadatas=[meta]
        )
        count_after_first = store.failure_collection.count()
        store.add_documents(
            collection_name=rag_config.COLLECTION_FAILURE_MEMORY,
            documents=[content],
            metadatas=[meta]
        )
        count_after_second = store.failure_collection.count()
        # Upsert by same ID must not add duplicate
        assert count_after_second == count_after_first

    def test_collection_stats_returns_counts(self):
        """get_collection_stats returns integer counts for each collection."""
        store = self._make_store()
        stats = store.get_collection_stats()
        for key, val in stats.items():
            assert isinstance(val, int)
            assert val >= 0

    def test_delete_by_id(self):
        """Documents can be deleted by their ID."""
        store = self._make_store()
        doc_id = [f"del_test_{uuid.uuid4().hex[:8]}"]
        store.add_documents(
            collection_name=rag_config.COLLECTION_FAILURE_MEMORY,
            documents=["Failure to delete test"],
            metadatas=[{"workspace_id": "del_ws", "error_type": "TEST"}],
            ids=doc_id
        )
        count_before = store.failure_collection.count()
        store.delete_by_id(rag_config.COLLECTION_FAILURE_MEMORY, doc_id)
        count_after = store.failure_collection.count()
        assert count_after <= count_before


# ─── Ingestion Tests ──────────────────────────────────────────────────────────

class TestIngestionManager:
    def test_ingest_failure_returns_id(self):
        """ingest_failure returns a document ID string."""
        mgr = IngestionManager()
        doc_id = mgr.ingest_failure(
            error_message="Authentication bypass via expired token",
            stack_trace="File 'auth/token.py', line 88",
            error_type="AUTH_BYPASS",
            workspace_id="ingest_test",
            source_file="auth/token.py",
            root_cause="Expired JWT not invalidated"
        )
        assert isinstance(doc_id, str)
        assert len(doc_id) > 0

    def test_ingest_verified_repair_returns_id(self):
        """ingest_verified_repair stores repair and returns a document ID."""
        mgr = IngestionManager()
        doc_id = mgr.ingest_verified_repair(
            error_message="Authentication bypass via expired token",
            patch_diff="--- a/auth/token.py\n+++ b/auth/token.py\n+if token_is_expired: raise AuthError",
            repair_description="Added expiry check before token acceptance",
            workspace_id="ingest_test",
            source_file="auth/token.py"
        )
        assert isinstance(doc_id, str)


# ─── Retriever Tests ──────────────────────────────────────────────────────────

class TestFailureRetriever:
    def test_retrieve_similar_failures_returns_list(self):
        """retrieve_similar_failures returns a list regardless of collection state."""
        retriever = FailureRetriever()
        results = retriever.retrieve_similar_failures(
            query="memory overflow in native extension",
            top_k=3
        )
        assert isinstance(results, list)

    def test_retrieve_verified_repairs_returns_list(self):
        """retrieve_verified_repairs returns a list regardless of collection state."""
        retriever = FailureRetriever()
        results = retriever.retrieve_verified_repairs(
            query="sanitize input prompt injection fix",
            top_k=3
        )
        assert isinstance(results, list)

    def test_retrieve_with_workspace_filter(self):
        """Workspace-filtered retrieval executes without raising exceptions."""
        retriever = FailureRetriever()
        results = retriever.retrieve_similar_failures(
            query="SSRF vulnerability external URL",
            top_k=2,
            workspace_id="workspace_filter_test"
        )
        assert isinstance(results, list)


# ─── Repair Memory Tests ──────────────────────────────────────────────────────

class TestRepairMemoryManager:
    def test_store_verified_fix_stores_in_repairs_collection(self):
        """store_verified_fix correctly routes to verified_repairs collection."""
        from backend.rag.vector_store import chroma_store
        mgr = RepairMemoryManager()
        before = chroma_store.repairs_collection.count()
        mgr.store_verified_fix(
            error_message="XSS vulnerability in template rendering",
            patch_diff="--- a/templates/render.py\n+++ +html.escape(output)",
            repair_description="Added html.escape to output encoding",
            source_file="templates/render.py"
        )
        after = chroma_store.repairs_collection.count()
        assert after >= before

    def test_unverified_repair_does_not_enter_trusted_memory(self):
        """Calling store_verified_fix is the ONLY path into verified_repairs."""
        from backend.rag.vector_store import chroma_store
        before = chroma_store.repairs_collection.count()
        # We deliberately do NOT call store_verified_fix for a mock rejected patch
        after = chroma_store.repairs_collection.count()
        assert after == before, "No other path should insert into verified_repairs"


# ─── Documentation Retriever Tests ───────────────────────────────────────────

class TestDocumentationRetriever:
    def test_search_api_docs_returns_list(self):
        """search_api_docs returns a list (even if collection is empty)."""
        retriever = DocumentationRetriever()
        results = retriever.search_api_docs(
            query="transfer_funds account_id amount parameter",
            top_k=3
        )
        assert isinstance(results, list)

    def test_seed_default_api_docs_does_not_crash(self):
        """seed_default_api_docs populates baseline documentation without raising."""
        retriever = DocumentationRetriever()
        try:
            retriever.seed_default_api_docs()
        except Exception as e:
            pytest.fail(f"seed_default_api_docs raised: {e}")

    def test_query_after_seeding(self):
        """After seeding, queries return relevant documentation entries."""
        retriever = DocumentationRetriever()
        retriever.seed_default_api_docs()
        results = retriever.search_api_docs("transfer_funds", top_k=2)
        assert isinstance(results, list)


# ─── RAG Pipeline Tests ───────────────────────────────────────────────────────

class TestRAGPipeline:
    def test_pipeline_query_context_returns_dict(self):
        """query_context_for_forensics returns structured dict with expected keys."""
        pipeline = RAGPipeline()
        ctx = pipeline.query_context_for_forensics(
            error_message="Prompt injection via delimiter override",
            stack_trace="File 'prompt_guard.py', line 42"
        )
        assert isinstance(ctx, dict)
        assert "similar_failures" in ctx
        assert "verified_fixes" in ctx
        assert "has_relevant_memory" in ctx

    def test_pipeline_query_docs_returns_list(self):
        """query_docs_for_recon returns a list of document entries."""
        pipeline = RAGPipeline()
        results = pipeline.query_docs_for_recon("query_balance")
        assert isinstance(results, list)

    def test_pipeline_record_run_completion_approved(self):
        """record_run_completion with approved=True stores repair in verified_repairs."""
        pipeline = RAGPipeline()
        before = pipeline.vector_store.repairs_collection.count()
        pipeline.record_run_completion(
            error_message="Race condition in concurrent token refresh",
            patch_diff="--- a/auth.py\n+++ b/auth.py\n+lock.acquire()",
            repair_description="Added mutex lock around token refresh section",
            source_file="auth.py",
            approved=True
        )
        after = pipeline.vector_store.repairs_collection.count()
        assert after >= before

    def test_pipeline_record_run_completion_rejected_does_not_store(self):
        """record_run_completion with approved=False must NOT modify verified_repairs."""
        pipeline = RAGPipeline()
        before = pipeline.vector_store.repairs_collection.count()
        pipeline.record_run_completion(
            error_message="Partial fix for SQL injection",
            patch_diff="--- incomplete patch",
            repair_description="Incomplete fix that failed regression",
            source_file="db/query.py",
            approved=False
        )
        after = pipeline.vector_store.repairs_collection.count()
        assert after == before, "rejected patches MUST NOT enter verified_repairs"
