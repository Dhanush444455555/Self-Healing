"""
NVIDIA LLM Configuration.
Centralized settings for NVIDIA NIM endpoints, models, and fallback behavior.
"""
import os
from pydantic import BaseModel
from pathlib import Path

class LLMConfig(BaseModel):
    api_key: str = os.getenv("NVIDIA_API_KEY", "")
    model: str = os.getenv("NVIDIA_MODEL", "nvidia/nemotron-3.5-lightning-30b-a3b")
    base_url: str = os.getenv("NVIDIA_BASE_URL", "https://integrate.api.nvidia.com/v1")
    temperature: float = float(os.getenv("LLM_TEMPERATURE", "0.2"))
    max_tokens: int = int(os.getenv("LLM_MAX_TOKENS", "4096"))
    timeout_seconds: int = int(os.getenv("LLM_TIMEOUT", "45"))
    enable_mock_fallback: bool = os.getenv("ENABLE_MOCK_FALLBACK", "true").lower() == "true"

llm_config = LLMConfig()
