"""
Aegis-Agent FastAPI Application Entrypoint.
Multi-Agent Self-Healing Workflow & Sandbox QA Swarm powered by NVIDIA NIM & LangGraph.
"""
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from backend.api.routes import router as api_router
from backend.core.events import event_bus
from backend.core.config import settings
from backend.database.connection import init_db

app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description="Aegis-Agent: Multi-Agent AI Reliability & Self-Healing Platform (NVIDIA NIM & LangGraph)"
)

# Initialize database schema
init_db()

# Enable CORS for frontend connectivity
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include contract REST API routes (both with and without /api prefix for frontend flexibility)
app.include_router(api_router, prefix=settings.API_PREFIX)
app.include_router(api_router)

# WebSocket endpoint matching shared contract: WS /ws/runs/{run_id}
@app.websocket("/ws/runs/{run_id}")
async def websocket_run_endpoint(websocket: WebSocket, run_id: str):
    await event_bus.connect(run_id, websocket)
    try:
        while True:
            # Keep connection open to listen for client pings or commands
            data = await websocket.receive_text()
    except WebSocketDisconnect:
        event_bus.disconnect(run_id, websocket)
    except Exception:
        event_bus.disconnect(run_id, websocket)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.main:app", host=settings.HOST, port=settings.PORT, reload=settings.DEBUG)
