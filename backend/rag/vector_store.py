"""
ChromaDB Persistent Vector Store Manager for Aegis-Agent.
Manages three isolated collections:
1. failure_memory
2. verified_repairs
3. api_documentation
"""
import os
import hashlib
from pathlib import Path
from typing import List, Dict, Any, Optional
import chromadb
from chromadb.config import Settings as ChromaSettings

from backend.rag.config import rag_config
from backend.rag.embeddings import nvidia_embeddings
from backend.rag.exceptions import VectorStoreError

class ChromaVectorStore:
    def __init__(self, persist_dir: Optional[str] = None):
        self.persist_dir = persist_dir or rag_config.CHROMA_PERSIST_DIRECTORY
        Path(self.persist_dir).mkdir(parents=True, exist_ok=True)

        self._client = chromadb.PersistentClient(
            path=self.persist_dir,
            settings=ChromaSettings(anonymized_telemetry=False)
        )

        # Initialize collections
        self.failure_collection = self._get_or_create_collection(rag_config.COLLECTION_FAILURE_MEMORY)
        self.repairs_collection = self._get_or_create_collection(rag_config.COLLECTION_VERIFIED_REPAIRS)
        self.docs_collection = self._get_or_create_collection(rag_config.COLLECTION_API_DOCS)

    def _get_or_create_collection(self, name: str):
        try:
            return self._client.get_or_create_collection(
                name=name,
                metadata={"hnsw:space": "cosine"}
            )
        except Exception as e:
            raise VectorStoreError(f"Failed to access ChromaDB collection '{name}': {str(e)}")

    def _generate_doc_id(self, content: str, metadata: Dict[str, Any]) -> str:
        """Deterministic ID generation to detect duplicates."""
        key = f"{metadata.get('workspace_id', '')}_{metadata.get('error_type', '')}_{content[:200]}"
        return hashlib.sha256(key.encode("utf-8")).hexdigest()[:24]

    def add_documents(
        self,
        collection_name: str,
        documents: List[str],
        metadatas: List[Dict[str, Any]],
        ids: Optional[List[str]] = None
    ) -> List[str]:
        """
        Generates NVIDIA Nemotron embeddings and indexes documents into specified collection.
        """
        if not documents:
            return []

        collection = self._get_collection_by_name(collection_name)

        if ids is None:
            ids = [self._generate_doc_id(doc, meta) for doc, meta in zip(documents, metadatas)]

        try:
            # Generate real embeddings via NVIDIA API
            embeddings = nvidia_embeddings.embed_documents(documents)

            # Sanitize metadata values for ChromaDB (no nested dicts/lists or None)
            clean_metadatas = []
            for meta in metadatas:
                clean_meta = {}
                for k, v in meta.items():
                    if v is None:
                        clean_meta[k] = ""
                    elif isinstance(v, (str, int, float, bool)):
                        clean_meta[k] = v
                    else:
                        clean_meta[k] = str(v)
                clean_metadatas.append(clean_meta)

            collection.upsert(
                ids=ids,
                documents=documents,
                embeddings=embeddings,
                metadatas=clean_metadatas
            )
            return ids
        except Exception as e:
            raise VectorStoreError(f"Failed to add documents to '{collection_name}': {str(e)}")

    def query_similar(
        self,
        collection_name: str,
        query_text: str,
        top_k: int = 5,
        where_filter: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """
        Performs semantic similarity retrieval using NVIDIA query embedding.
        """
        collection = self._get_collection_by_name(collection_name)

        if collection.count() == 0:
            return []

        try:
            query_embedding = nvidia_embeddings.embed_query(query_text)
            n_results = min(top_k, collection.count())

            query_kwargs = {
                "query_embeddings": [query_embedding],
                "n_results": n_results,
                "include": ["documents", "metadatas", "distances"]
            }
            if where_filter:
                query_kwargs["where"] = where_filter

            results = collection.query(**query_kwargs)

            output = []
            if results and results.get("documents") and results["documents"][0]:
                docs = results["documents"][0]
                metas = results["metadatas"][0] if results.get("metadatas") else [{}] * len(docs)
                dists = results["distances"][0] if results.get("distances") else [0.0] * len(docs)

                for doc, meta, dist in zip(docs, metas, dists):
                    # Cosine distance: smaller distance = higher similarity
                    similarity = round(1.0 - dist, 4)
                    output.append({
                        "document": doc,
                        "metadata": meta,
                        "similarity_score": similarity
                    })

            return output
        except Exception as e:
            err_str = str(e)
            # ChromaDB Rust backend: HNSW index files not flushed to disk yet — treat as empty.
            if "Nothing found on disk" in err_str or "hnsw segment" in err_str.lower():
                return []
            raise VectorStoreError(f"Query failed on collection '{collection_name}': {err_str}")

    def delete_by_id(self, collection_name: str, doc_ids: List[str]):
        collection = self._get_collection_by_name(collection_name)
        collection.delete(ids=doc_ids)

    def get_collection_stats(self) -> Dict[str, int]:
        return {
            rag_config.COLLECTION_FAILURE_MEMORY: self.failure_collection.count(),
            rag_config.COLLECTION_VERIFIED_REPAIRS: self.repairs_collection.count(),
            rag_config.COLLECTION_API_DOCS: self.docs_collection.count()
        }

    def _get_collection_by_name(self, name: str):
        if name == rag_config.COLLECTION_FAILURE_MEMORY:
            return self.failure_collection
        elif name == rag_config.COLLECTION_VERIFIED_REPAIRS:
            return self.repairs_collection
        elif name == rag_config.COLLECTION_API_DOCS:
            return self.docs_collection
        else:
            return self._get_or_create_collection(name)

chroma_store = ChromaVectorStore()
