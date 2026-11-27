"""
Aegis-Agent Core Configuration.
Loads system settings, database URLs, and feature flags from environment variables.
"""
import os
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import List

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="allow")

    PROJECT_NAME: str = "Aegis-Agent"
    VERSION: str = "1.0.0"
    API_PREFIX: str = "/api"
    HOST: str = os.getenv("HOST", "0.0.0.0")
    PORT: int = int(os.getenv("PORT", "8000"))
    DEBUG: bool = os.getenv("DEBUG", "true").lower() == "true"
    
    # CORS
    CORS_ORIGINS: List[str] = [
        "http://localhost:3000",
        "http://localhost:5173",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:5173",
        "*"
    ]
    
    # Database
    BASE_DIR: Path = Path(__file__).resolve().parent.parent.parent
    DB_PATH: str = os.getenv("DB_PATH", str(BASE_DIR / "backend" / "aegis_runs.db"))
    
    # Swarm Execution Settings
    MAX_REPAIR_ATTEMPTS: int = 2
    SANDBOX_TIMEOUT_SECONDS: int = 15
    SIMULATED_STEP_DELAY: float = 0.5  # Realistic agent pacing for live UI visualization

settings = Settings()
