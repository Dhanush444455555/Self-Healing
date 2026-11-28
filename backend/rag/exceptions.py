"""
RAG Exceptions for Aegis-Agent.
"""

class RAGException(Exception):
    """Base exception for all RAG operations."""
    pass

class EmbeddingGenerationError(RAGException):
    """Raised when NVIDIA embedding generation fails."""
    pass

class VectorStoreError(RAGException):
    """Raised when ChromaDB collection operations fail."""
    pass

class DocumentLoadingError(RAGException):
    """Raised when loading or parsing documents fails."""
    pass

class RetrievalError(RAGException):
    """Raised when semantic retrieval query fails."""
    pass
