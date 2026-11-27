"""
Aegis-Agent Real-Time Event Bus.
Publishes event streams over WebSockets matching all 16 specified event types:
- RUN_STARTED, ANALYSIS_STARTED, SECURITY_TEST_STARTED, FAILURE_DETECTED,
  ROOT_CAUSE_FOUND, REPAIR_STARTED, PATCH_GENERATED, PATCH_VALIDATED,
  SANDBOX_STARTED, TESTS_COMPLETED, EVALUATION_COMPLETED, APPROVAL_REQUIRED,
  REPAIR_APPROVED, REPAIR_REJECTED, RUN_COMPLETED, RUN_FAILED
"""
from typing import Dict, List, Any, Optional
from fastapi import WebSocket, WebSocketDisconnect
from datetime import datetime
from backend.schemas.events import EventType, WorkflowEvent

class EventBus:
    def __init__(self):
        # Map run_id -> list of active WebSocket client connections
        self.active_connections: Dict[str, List[WebSocket]] = {}
        # In-memory history of events for replay upon reconnection
        self._event_history: Dict[str, List[WorkflowEvent]] = {}

    async def connect(self, run_id: str, websocket: WebSocket):
        await websocket.accept()
        if run_id not in self.active_connections:
            self.active_connections[run_id] = []
        self.active_connections[run_id].append(websocket)

        # Send initial handshake event
        await websocket.send_json({
            "event": "connected",
            "run_id": run_id,
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "message": f"Connected to Aegis-Agent event stream for run {run_id}"
        })

        # Replay past events for this run if client is reconnecting
        if run_id in self._event_history:
            for past_evt in self._event_history[run_id]:
                try:
                    await websocket.send_json(past_evt.model_dump())
                except Exception:
                    break

    def disconnect(self, run_id: str, websocket: WebSocket):
        if run_id in self.active_connections:
            if websocket in self.active_connections[run_id]:
                self.active_connections[run_id].remove(websocket)
            if not self.active_connections[run_id]:
                del self.active_connections[run_id]

    async def publish(self, run_id: str, event_type: str, data: Any = None, message: str = "", status: str = "running"):
        """Broadcast an event to all subscribers of run_id and archive for replay."""
        evt = WorkflowEvent(
            run_id=run_id,
            event_type=event_type if isinstance(event_type, str) else event_type.value,
            timestamp=datetime.utcnow().isoformat() + "Z",
            status=status,
            message=message,
            data=data if isinstance(data, dict) else (data.model_dump() if hasattr(data, "model_dump") else {"detail": str(data)})
        )

        # Store in replay buffer
        if run_id not in self._event_history:
            self._event_history[run_id] = []
        self._event_history[run_id].append(evt)

        if run_id in self.active_connections:
            payload = evt.model_dump()
            dead_connections = []
            for connection in self.active_connections[run_id]:
                try:
                    await connection.send_json(payload)
                except Exception:
                    dead_connections.append(connection)
            for dead in dead_connections:
                self.disconnect(run_id, dead)

event_bus = EventBus()
