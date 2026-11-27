"""
Aegis-Agent Real-Time Event Bus.
Publishes event streams over WebSockets matching requirement 6:
- agent_started
- agent_completed
- test_failed
- failure_detected
- patch_created
- regression_completed
- approval_required
- release_approved
- release_rejected
"""
from typing import Dict, List, Any, Optional
from fastapi import WebSocket, WebSocketDisconnect
from datetime import datetime
import json

class EventType:
    AGENT_STARTED = "agent_started"
    AGENT_COMPLETED = "agent_completed"
    TEST_FAILED = "test_failed"
    FAILURE_DETECTED = "failure_detected"
    PATCH_CREATED = "patch_created"
    REGRESSION_COMPLETED = "regression_completed"
    APPROVAL_REQUIRED = "approval_required"
    RELEASE_APPROVED = "release_approved"
    RELEASE_REJECTED = "release_rejected"
    RUN_FINISHED = "run_finished"

class EventBus:
    def __init__(self):
        # Map run_id -> list of active WebSocket client connections
        self.active_connections: Dict[str, List[WebSocket]] = {}

    async def connect(self, run_id: str, websocket: WebSocket):
        await websocket.accept()
        if run_id not in self.active_connections:
            self.active_connections[run_id] = []
        self.active_connections[run_id].append(websocket)
        await websocket.send_json({
            "event": "connected",
            "run_id": run_id,
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "message": f"Connected to Aegis-Agent event stream for run {run_id}"
        })

    def disconnect(self, run_id: str, websocket: WebSocket):
        if run_id in self.active_connections:
            if websocket in self.active_connections[run_id]:
                self.active_connections[run_id].remove(websocket)
            if not self.active_connections[run_id]:
                del self.active_connections[run_id]

    async def publish(self, run_id: str, event_type: str, data: Any):
        """Broadcast an event to all subscribers of run_id."""
        if run_id in self.active_connections:
            payload = {
                "event": event_type,
                "run_id": run_id,
                "timestamp": datetime.utcnow().isoformat() + "Z",
                "data": data
            }
            dead_connections = []
            for connection in self.active_connections[run_id]:
                try:
                    await connection.send_json(payload)
                except Exception:
                    dead_connections.append(connection)
            for dead in dead_connections:
                self.disconnect(run_id, dead)

event_bus = EventBus()
