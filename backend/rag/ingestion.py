"""
Ingestion Manager: Handles ingestion of failures, verified repairs, and API documentation
into ChromaDB with NVIDIA embeddings.
"""
from typing import Dict, Any, List, Optional
from backend.rag.config import rag_config
from backend.rag.vector_store import chroma_store
from backend.rag.document_loader import document_loader
from backend.rag.chunking import text_chunker

class IngestionManager:
    def ingest_failure(
        self,
        error_message: str,
        stack_trace: str,
        error_type: str,
        workspace_id: str = "default",
        source_file: str = "",
        root_cause: str = "",
        metadata: Optional[Dict[str, Any]] = None
    ) -> str:
        """Ingests an unverified or verified failure into failure_memory."""
        doc_text = document_loader.format_failure_document(
            error_message=error_message,
            stack_trace=stack_trace,
            error_type=error_type,
            source_file=source_file,
            root_cause=root_cause
        )

        meta = {
            "workspace_id": workspace_id,
            "error_type": error_type,
            "source_file": source_file,
            "language": "python",
            **(metadata or {})
        }

        doc_ids = chroma_store.add_documents(
            collection_name=rag_config.COLLECTION_FAILURE_MEMORY,
            documents=[doc_text],
            metadatas=[meta]
        )
        return doc_ids[0]

    def ingest_verified_repair(
        self,
        error_message: str,
        patch_diff: str,
        repair_description: str,
        workspace_id: str = "default",
        source_file: str = "",
        test_summary: str = "100% Regression Verified",
        metadata: Optional[Dict[str, Any]] = None
    ) -> str:
        """
        STRICT REQUIREMENT: Only ingested after patch validation, regression test,
        and Gatekeeper approval.
        """
        doc_text = document_loader.format_repair_document(
            error_message=error_message,
            patch_diff=patch_diff,
            repair_description=repair_description,
            source_file=source_file,
            test_summary=test_summary
        )

        meta = {
            "workspace_id": workspace_id,
            "repair_status": "VERIFIED_SUCCESS",
            "source_file": source_file,
            "language": "python",
            **(metadata or {})
        }

        doc_ids = chroma_store.add_documents(
            collection_name=rag_config.COLLECTION_VERIFIED_REPAIRS,
            documents=[doc_text],
            metadatas=[meta]
        )
        return doc_ids[0]

    def ingest_api_documentation(
        self,
        doc_content: str,
        library_name: str,
        version: str = "latest",
        workspace_id: str = "global",
        metadata: Optional[Dict[str, Any]] = None
    ) -> List[str]:
        """Chunks and indexes API documentation for Recon Agent inspection."""
        chunks = text_chunker.chunk_text(
            doc_content,
            chunk_size=rag_config.RAG_CHUNK_SIZE,
            chunk_overlap=rag_config.RAG_CHUNK_OVERLAP
        )

        metadatas = [
            {
                "library_name": library_name,
                "version": version,
                "workspace_id": workspace_id,
                "chunk_index": i,
                **(metadata or {})
            }
            for i in range(len(chunks))
        ]

        return chroma_store.add_documents(
            collection_name=rag_config.COLLECTION_API_DOCS,
            documents=chunks,
            metadatas=metadatas
        )

ingestion_manager = IngestionManager()
