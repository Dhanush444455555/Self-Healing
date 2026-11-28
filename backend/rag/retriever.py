"""
Semantic Retriever for Aegis-Agent.
Performs NVIDIA vector search across failure memory and verified repairs.
"""
from typing import List, Dict, Any, Optional
from backend.rag.config import rag_config
from backend.rag.vector_store import chroma_store
from backend.rag.exceptions import RetrievalError

class FailureRetriever:
    def retrieve_similar_failures(
        self,
        query: str,
        workspace_id: Optional[str] = None,
        top_k: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        """Searches failure_memory collection for past errors matching the current query."""
        k = top_k or rag_config.RAG_TOP_K
        where_filter = {"workspace_id": workspace_id} if workspace_id else None
        return chroma_store.query_similar(
            collection_name=rag_config.COLLECTION_FAILURE_MEMORY,
            query_text=query,
            top_k=k,
            where_filter=where_filter
        )

    def retrieve_verified_repairs(
        self,
        query: str,
        workspace_id: Optional[str] = None,
        top_k: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        """Searches verified_repairs collection for proven patches to assist Patch Agent."""
        k = top_k or rag_config.RAG_TOP_K
        where_filter = {"workspace_id": workspace_id} if workspace_id else None
        return chroma_store.query_similar(
            collection_name=rag_config.COLLECTION_VERIFIED_REPAIRS,
            query_text=query,
            top_k=k,
            where_filter=where_filter
        )

failure_retriever = FailureRetriever()
