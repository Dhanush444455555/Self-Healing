"""
NVIDIA Nemotron 3.5 Embed 1B Integration.
Generates 2048-dimensional dense vector embeddings using the official NVIDIA NIM API.
Properly supports 'passage' (document) and 'query' (search) input modes.
"""
import time
import requests
from typing import List, Optional
from backend.rag.config import rag_config
from backend.rag.exceptions import EmbeddingGenerationError

class NVIDIAEmbeddings:
    """
    Client for NVIDIA Nemotron 3.5 Embed 1B embedding endpoint.
    """
    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        model: Optional[str] = None,
        timeout: Optional[int] = None
    ):
        self.api_key = api_key or rag_config.NVIDIA_API_KEY
        self.base_url = (base_url or rag_config.NVIDIA_BASE_URL).rstrip("/")
        self.model = model or rag_config.NVIDIA_EMBEDDING_MODEL
        self.timeout = timeout or rag_config.EMBEDDING_TIMEOUT
        self.dimension = rag_config.EMBEDDING_DIMENSION

    def _call_api(self, texts: List[str], input_type: str = "passage") -> List[List[float]]:
        """Makes HTTP POST request to NVIDIA embeddings endpoint."""
        if not texts:
            return []

        url = f"{self.base_url}/embeddings"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Accept": "application/json",
            "Content-Type": "application/json"
        }

        # Filter empty strings to avoid 400 Bad Request
        sanitized_texts = [t if t.strip() else "[EMPTY_INPUT]" for t in texts]

        payload = {
            "input": sanitized_texts,
            "model": self.model,
            "input_type": input_type,
            "encoding_format": "float"
        }

        try:
            resp = requests.post(url, headers=headers, json=payload, timeout=self.timeout)
            if resp.status_code == 200:
                data = resp.json().get("data", [])
                # Ensure ordered by index
                data_sorted = sorted(data, key=lambda x: x.get("index", 0))
                embeddings = [item["embedding"] for item in data_sorted]
                return embeddings
            else:
                raise EmbeddingGenerationError(
                    f"NVIDIA API Error {resp.status_code}: {resp.text}"
                )
        except requests.RequestException as e:
            raise EmbeddingGenerationError(f"Network error calling NVIDIA embeddings: {str(e)}")

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        """
        Embeds a list of documents or code passages using input_type='passage'.
        Batches automatically according to EMBEDDING_BATCH_SIZE.
        """
        if not texts:
            return []

        all_embeddings = []
        batch_size = rag_config.EMBEDDING_BATCH_SIZE

        for i in range(0, len(texts), batch_size):
            batch = texts[i:i + batch_size]
            embeddings = self._call_api(batch, input_type="passage")
            all_embeddings.extend(embeddings)

        return all_embeddings

    def embed_query(self, text: str) -> List[float]:
        """
        Embeds a single search query using input_type='query'.
        """
        results = self._call_api([text], input_type="query")
        if not results:
            raise EmbeddingGenerationError("No embedding returned for query.")
        return results[0]

nvidia_embeddings = NVIDIAEmbeddings()
