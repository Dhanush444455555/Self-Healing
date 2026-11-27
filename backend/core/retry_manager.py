"""
Retry Manager: Prevents infinite loops and enforces configurable repair retry limits (default 3).
"""
import os
from typing import Dict, Any

class RetryManager:
    def __init__(self, default_max_attempts: int = 3):
        self.max_attempts = int(os.getenv("MAX_REPAIR_ATTEMPTS", str(default_max_attempts)))

    def can_retry(self, current_attempt: int) -> bool:
        """Returns True if current attempts have not exceeded max allowed retries."""
        return current_attempt < self.max_attempts

    def increment(self, state: Dict[str, Any]) -> int:
        """Safely increments repair_attempts counter in workflow state."""
        state["repair_attempts"] = state.get("repair_attempts", 0) + 1
        return state["repair_attempts"]

retry_manager = RetryManager()
