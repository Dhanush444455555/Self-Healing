"""
Standardized API Response Models for Aegis-Agent.
"""
from typing import Dict, Any, Optional, List
from pydantic import BaseModel
from datetime import datetime

class HealthResponse(BaseModel):
    status: str = "healthy"
    version: str = "1.0.0"
    uptime_seconds: float
    active_runs: int
    nvidia_model: str
    llm_mode: str  # "live_nvidia_nim" or "mock_fallback"

class RunInitiateResponse(BaseModel):
    run_id: str
    scenario: str
    status: str = "running"
    created_at: str

class DecisionResponse(BaseModel):
    run_id: str
    status: str
    action_taken_at: str
    reviewer: str
    message: str
