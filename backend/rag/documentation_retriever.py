"""
Documentation Retriever: Enables the Recon Agent to retrieve API documentation
to verify correct API field names, function parameters, request/response formats,
library usage, and version-specific details.
"""
from typing import List, Dict, Any, Optional
from backend.rag.config import rag_config
from backend.rag.vector_store import chroma_store
from backend.rag.ingestion import ingestion_manager

class DocumentationRetriever:
    def search_api_docs(
        self,
        query: str,
        library_name: Optional[str] = None,
        top_k: int = 3
    ) -> List[Dict[str, Any]]:
        """Retrieves relevant documentation snippets for Recon Agent verification."""
        where_filter = {"library_name": library_name} if library_name else None
        return chroma_store.query_similar(
            collection_name=rag_config.COLLECTION_API_DOCS,
            query_text=query,
            top_k=top_k,
            where_filter=where_filter
        )

    def seed_default_api_docs(self):
        """Seeds common API documentation for standard demo services."""
        if chroma_store.docs_collection.count() > 0:
            return

        fastapi_doc = """
FastAPI Transfer API Documentation
Endpoint: POST /api/v1/transfer
Parameters:
  - account_id (str, required): Unique account identifier, format ACC_XXXX
  - amount (float, required): Positive transaction amount
  - idempotency_key (str, required): Unique UUID to prevent double charges
Safety Requirements:
  - Validates delimiter neutralization.
  - Dangerous write operation requires elevated authorization token.
"""
        ingestion_manager.ingest_api_documentation(
            doc_content=fastapi_doc,
            library_name="FastAPI",
            version="0.110.0"
        )

doc_retriever = DocumentationRetriever()
