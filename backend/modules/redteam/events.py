"""
Structured security & QA event emitter.
Produces the required events:
- test_started
- fault_injected
- vulnerability_detected
- sandbox_completed
- test_passed
- test_failed
"""
from typing import Any, Awaitable, Callable, Dict, List, Optional
from backend.modules.redteam.schemas import SecurityEvent


class SecurityEventType:
    TEST_STARTED = "test_started"
    FAULT_INJECTED = "fault_injected"
    VULNERABILITY_DETECTED = "vulnerability_detected"
    SANDBOX_COMPLETED = "sandbox_completed"
    TEST_PASSED = "test_passed"
    TEST_FAILED = "test_failed"


EventCallback = Callable[[SecurityEvent], Optional[Awaitable[None]]]


class SecurityEventEmitter:
    """Collects structured security events and optionally forwards them to a callback."""

    def __init__(
        self,
        run_id: Optional[str] = None,
        callback: Optional[EventCallback] = None,
    ):
        self.run_id = run_id
        self.callback = callback
        self.events: List[SecurityEvent] = []

    async def emit(
        self,
        event_type: str,
        test_id: Optional[str] = None,
        data: Optional[Dict[str, Any]] = None,
    ) -> SecurityEvent:
        event = SecurityEvent(
            event=event_type,
            run_id=self.run_id,
            test_id=test_id,
            data=data or {},
        )
        self.events.append(event)
        if self.callback is not None:
            result = self.callback(event)
            if result is not None and hasattr(result, "__await__"):
                await result
        return event

    def emit_sync(
        self,
        event_type: str,
        test_id: Optional[str] = None,
        data: Optional[Dict[str, Any]] = None,
    ) -> SecurityEvent:
        event = SecurityEvent(
            event=event_type,
            run_id=self.run_id,
            test_id=test_id,
            data=data or {},
        )
        self.events.append(event)
        return event

