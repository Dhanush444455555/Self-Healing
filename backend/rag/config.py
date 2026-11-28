"""
RAG Configuration for Aegis-Agent.
Configures NVIDIA Nemotron 3.5 Embed 1B and ChromaDB settings.
"""
import os
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent.parent

class RAGConfig(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="allow")

    # NVIDIA Embedding Settings
    NVIDIA_API_KEY: str = os.getenv(
        "NVIDIA_API_KEY",
        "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"
    )
    NVIDIA_BASE_URL: str = os.getenv("NVIDIA_BASE_URL", "https://integrate.api.nvidia.com/v1")
    NVIDIA_EMBEDDING_MODEL: str = os.getenv("NVIDIA_EMBEDDING_MODEL", "nvidia/nemotron-3.5-embed-1b")
    EMBEDDING_DIMENSION: int = 2048
    EMBEDDING_TIMEOUT: int = 20
    EMBEDDING_BATCH_SIZE: int = 32

    # ChromaDB Settings
    CHROMA_PERSIST_DIRECTORY: str = os.getenv(
        "CHROMA_PERSIST_DIRECTORY",
        str(BASE_DIR / "backend" / "data" / "chroma")
    )

    # Retrieval Settings
    RAG_ENABLED: bool = os.getenv("RAG_ENABLED", "true").lower() == "true"
    RAG_TOP_K: int = int(os.getenv("RAG_TOP_K", "5"))
    RAG_CHUNK_SIZE: int = int(os.getenv("RAG_CHUNK_SIZE", "1000"))
    RAG_CHUNK_OVERLAP: int = int(os.getenv("RAG_CHUNK_OVERLAP", "150"))

    # Collection Names
    COLLECTION_FAILURE_MEMORY: str = "failure_memory"
    COLLECTION_VERIFIED_REPAIRS: str = "verified_repairs"
    COLLECTION_API_DOCS: str = "api_documentation"

rag_config = RAGConfig()
