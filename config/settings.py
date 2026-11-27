"""
Central configuration for Aegis-Agent.
Loads from environment variables with sensible defaults.
"""
import os
from pydantic import BaseModel

class Settings(BaseModel):
    PROJECT_NAME: str = "Aegis-Agent"
    VERSION: str = "1.0.0"
    API_PREFIX: str = "/api"
    HOST: str = os.getenv("HOST", "0.0.0.0")
    PORT: int = int(os.getenv("PORT", "8000"))
    DEBUG: bool = os.getenv("DEBUG", "true").lower() == "true"
    CORS_ORIGINS: list[str] = [
        "http://localhost:3000",
        "http://localhost:5173",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:5173",
        "*"
    ]
    SANDBOX_TIMEOUT_SECONDS: int = 15
    LLM_API_KEY: str = os.getenv("LLM_API_KEY", "")
    MOCK_CHAOS_LATENCY: bool = True

settings = Settings()
