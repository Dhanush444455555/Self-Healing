"""
Aegis-Agent FastAPI Application Entrypoint.
Multi-Agent Self-Healing Workflow & Sandbox QA Swarm powered by NVIDIA NIM & LangGraph.
"""
import sys
from pathlib import Path

# Ensure project root is in sys.path when running as a direct script
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from starlette.responses import FileResponse
from backend.api.routes import router as api_router
from backend.api.analysis_routes import analysis_router
from backend.api.prompt_routes import router as prompt_router
from backend.api.hallucination_routes import router as hallucination_router
from backend.services.analysis_store import init_analysis_db
from backend.core.events import event_bus
from backend.core.config import settings
from backend.database.connection import init_db
import backend.database.models

app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description="Aegis-Agent: Multi-Agent AI Reliability & Self-Healing Platform (NVIDIA NIM & LangGraph)"
)

# Initialize database schema
init_db()
init_analysis_db()

# Enable CORS for frontend connectivity
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

from fastapi.staticfiles import StaticFiles

# Serve the AEGIS Command Center frontend at root / and /ui
FRONTEND_DIR = ROOT_DIR / "frontend"
FRONTEND_DIST = FRONTEND_DIR / "dist"
FRONTEND_DIST_ASSETS = FRONTEND_DIST / "assets"
FRONTEND_INDEX = FRONTEND_DIST / "index.html" if (FRONTEND_DIST / "index.html").exists() else FRONTEND_DIR / "index.html"

if FRONTEND_DIST_ASSETS.exists():
    app.mount("/assets", StaticFiles(directory=str(FRONTEND_DIST_ASSETS)), name="frontend_assets")

@app.get("/", include_in_schema=False)
@app.get("/ui", include_in_schema=False)
async def serve_frontend():
    target = FRONTEND_DIST / "index.html" if (FRONTEND_DIST / "index.html").exists() else FRONTEND_INDEX
    if target.exists():
        return FileResponse(target)
    return {"message": "AEGIS API online. Visit /docs for interactive API documentation."}

# Include contract REST API routes (both with and without /api prefix for frontend flexibility)
app.include_router(api_router, prefix=settings.API_PREFIX)
app.include_router(api_router)
# Analysis, Approval, Patch, Export routes
app.include_router(analysis_router)
# Prompt Library & Hallucination Detection routes
app.include_router(prompt_router)
app.include_router(hallucination_router)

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
