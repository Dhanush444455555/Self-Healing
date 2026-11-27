"""
WebSocket connection manager for real-time streaming of run events.
"""
from typing import Dict, List, Any
from fastapi import WebSocket, WebSocketDisconnect
import json

class ConnectionManager:
    def __init__(self):
        # Map run_id -> list of active WebSocket connections
        self.active_connections: Dict[str, List[WebSocket]] = {}

    async def connect(self, run_id: str, websocket: WebSocket):
        await websocket.accept()
        if run_id not in self.active_connections:
            self.active_connections[run_id] = []
        self.active_connections[run_id].append(websocket)
        # Send initial connected event
        await websocket.send_json({
            "event": "connected",
            "run_id": run_id,
            "message": f"Connected to real-time telemetry stream for run {run_id}"
        })

    def disconnect(self, run_id: str, websocket: WebSocket):
        if run_id in self.active_connections:
            if websocket in self.active_connections[run_id]:
                self.active_connections[run_id].remove(websocket)
            if not self.active_connections[run_id]:
                del self.active_connections[run_id]

    async def broadcast(self, run_id: str, event_type: str, data: Any):
        if run_id in self.active_connections:
            payload = {
                "event": event_type,
                "run_id": run_id,
                "data": data
            }
            disconnected = []
            for connection in self.active_connections[run_id]:
                try:
                    await connection.send_json(payload)
                except Exception:
                    disconnected.append(connection)
            for d in disconnected:
                self.disconnect(run_id, d)

ws_manager = ConnectionManager()
