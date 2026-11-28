"""
Unified RAG Pipeline for Aegis-Agent.
Orchestrates failure memory indexing, semantic context retrieval,
API documentation querying, and verified repair updates.
"""
from typing import Dict, Any, List, Optional
from backend.rag.retriever import failure_retriever
from backend.rag.ingestion import ingestion_manager
from backend.rag.repair_memory import repair_memory
from backend.rag.documentation_retriever import doc_retriever
from backend.rag.vector_store import chroma_store

class RAGPipeline:
    def __init__(self):
        self.retriever = failure_retriever
        self.ingestion = ingestion_manager
        self.repair_memory = repair_memory
        self.doc_retriever = doc_retriever
        self.vector_store = chroma_store

        # Ensure baseline docs are seeded
        self.doc_retriever.seed_default_api_docs()

    def query_context_for_forensics(self, error_message: str, stack_trace: str) -> Dict[str, Any]:
        """Provides historical context of similar failures and verified solutions."""
        query = f"{error_message}\n{stack_trace[:300]}"
        similar_failures = self.retriever.retrieve_similar_failures(query=query, top_k=3)
        verified_fixes = self.retriever.retrieve_verified_repairs(query=query, top_k=3)

        return {
            "similar_failures": similar_failures,
            "verified_fixes": verified_fixes,
            "has_relevant_memory": bool(similar_failures or verified_fixes)
        }

    def query_docs_for_recon(self, tool_or_field_name: str) -> List[Dict[str, Any]]:
        """Retrieves official documentation for tool or parameter validation."""
        return self.doc_retriever.search_api_docs(query=tool_or_field_name, top_k=3)

    def record_run_completion(
        self,
        error_message: str,
        patch_diff: str,
        repair_description: str,
        source_file: str,
        approved: bool
    ):
        """Only updates verified repairs if approved by Gatekeeper."""
        if approved:
            self.repair_memory.store_verified_fix(
                error_message=error_message,
                patch_diff=patch_diff,
                repair_description=repair_description,
                source_file=source_file
            )

rag_pipeline = RAGPipeline()
