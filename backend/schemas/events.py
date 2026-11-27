"""
Event types and schemas for Aegis-Agent WebSocket real-time event streaming.
"""
from enum import Enum
from typing import Dict, Any, Optional
from datetime import datetime
from pydantic import BaseModel, Field

class EventType(str, Enum):
    RUN_STARTED = "RUN_STARTED"
    ANALYSIS_STARTED = "ANALYSIS_STARTED"
    SECURITY_TEST_STARTED = "SECURITY_TEST_STARTED"
    FAILURE_DETECTED = "FAILURE_DETECTED"
    ROOT_CAUSE_FOUND = "ROOT_CAUSE_FOUND"
    REPAIR_STARTED = "REPAIR_STARTED"
    PATCH_GENERATED = "PATCH_GENERATED"
    PATCH_VALIDATED = "PATCH_VALIDATED"
    SANDBOX_STARTED = "SANDBOX_STARTED"
    TESTS_COMPLETED = "TESTS_COMPLETED"
    EVALUATION_COMPLETED = "EVALUATION_COMPLETED"
    APPROVAL_REQUIRED = "APPROVAL_REQUIRED"
    REPAIR_APPROVED = "REPAIR_APPROVED"
    REPAIR_REJECTED = "REPAIR_REJECTED"
    RUN_COMPLETED = "RUN_COMPLETED"
    RUN_FAILED = "RUN_FAILED"

class WorkflowEvent(BaseModel):
    run_id: str
    event_type: str
    timestamp: str = Field(default_factory=lambda: datetime.utcnow().isoformat() + "Z")
    status: str = "running"
    message: str = ""
    data: Optional[Dict[str, Any]] = None
