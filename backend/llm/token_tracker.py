"""
Token and latency tracking for NVIDIA NIM API calls.
"""
import time
from typing import Dict, Any

class TokenTracker:
    def __init__(self):
        self.total_prompt_tokens: int = 0
        self.total_completion_tokens: int = 0
        self.total_calls: int = 0
        self.total_latency_ms: float = 0.0

    def record_call(self, prompt_tokens: int = 0, completion_tokens: int = 0, latency_ms: float = 0.0):
        self.total_prompt_tokens += prompt_tokens
        self.total_completion_tokens += completion_tokens
        self.total_calls += 1
        self.total_latency_ms += latency_ms

    def get_summary(self) -> Dict[str, Any]:
        return {
            "total_calls": self.total_calls,
            "total_prompt_tokens": self.total_prompt_tokens,
            "total_completion_tokens": self.total_completion_tokens,
            "total_tokens": self.total_prompt_tokens + self.total_completion_tokens,
            "average_latency_ms": round(self.total_latency_ms / max(self.total_calls, 1), 2)
        }

token_tracker = TokenTracker()
