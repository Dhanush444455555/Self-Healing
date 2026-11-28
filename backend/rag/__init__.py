"""
Aegis-Agent RAG Package (Failure Memory & Semantic Documentation).
Powered by ChromaDB and NVIDIA Nemotron 3.5 Embed 1B.
"""
from backend.rag.config import rag_config
from backend.rag.embeddings import nvidia_embeddings
from backend.rag.vector_store import chroma_store
from backend.rag.retriever import failure_retriever
from backend.rag.ingestion import ingestion_manager
from backend.rag.repair_memory import repair_memory
from backend.rag.documentation_retriever import doc_retriever
from backend.rag.rag_pipeline import rag_pipeline
from backend.rag.exceptions import RAGException

__all__ = [
    "rag_config",
    "nvidia_embeddings",
    "chroma_store",
    "failure_retriever",
    "ingestion_manager",
    "repair_memory",
    "doc_retriever",
    "rag_pipeline",
    "RAGException"
]
