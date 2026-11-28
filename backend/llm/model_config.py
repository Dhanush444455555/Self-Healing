"""
NVIDIA LLM Configuration.
Centralized settings for NVIDIA NIM endpoints, models, and fallback behavior.
"""
import os
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent.parent

class LLMConfig(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=[str(BASE_DIR / "backend" / ".env"), str(BASE_DIR / ".env")],
        extra="allow"
    )

    NVIDIA_API_KEY: str = ""
    NVIDIA_MODEL: str = "nvidia/nemotron-3.5-lightning-30b-a3b"
    NVIDIA_BASE_URL: str = "https://integrate.api.nvidia.com/v1"
    LLM_TEMPERATURE: float = 0.2
    LLM_MAX_TOKENS: int = 4096
    LLM_TIMEOUT: int = 45
    ENABLE_MOCK_FALLBACK: bool = True

    @property
    def api_key(self) -> str:
        return self.NVIDIA_API_KEY or os.getenv("NVIDIA_API_KEY", "")

    @property
    def model(self) -> str:
        return self.NVIDIA_MODEL or os.getenv("NVIDIA_MODEL", "nvidia/nemotron-3.5-lightning-30b-a3b")

    @property
    def base_url(self) -> str:
        return self.NVIDIA_BASE_URL or os.getenv("NVIDIA_BASE_URL", "https://integrate.api.nvidia.com/v1")

    @property
    def temperature(self) -> float:
        return self.LLM_TEMPERATURE

    @property
    def max_tokens(self) -> int:
        return self.LLM_MAX_TOKENS

    @property
    def timeout_seconds(self) -> int:
        return self.LLM_TIMEOUT

    @property
    def enable_mock_fallback(self) -> bool:
        return self.ENABLE_MOCK_FALLBACK

llm_config = LLMConfig()
