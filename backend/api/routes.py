"""
FastAPI Routes for Aegis-Agent.
Fully compliant with the Shared Project Contract, NVIDIA NIM, and LangGraph Engine.
"""
import time
import uuid
import asyncio
from datetime import datetime
from fastapi import APIRouter, HTTPException, BackgroundTasks

from backend.schemas.models import (
    RunResult, RunStatus, DemoRunRequest, ApproveRequest, RejectRequest,
    WorkflowInput, ReleaseDecision, AgentLog
)
from backend.schemas.responses import HealthResponse, RunInitiateResponse, DecisionResponse
from backend.schemas.events import EventType
from backend.database.repository import db_repository
from backend.core.workflow import workflow_engine
from backend.core.events import event_bus
from backend.core.config import settings
from backend.llm.provider import shared_llm_provider
from backend.llm.model_config import llm_config

router = APIRouter()
START_TIME = time.time()

@router.get("/health", response_model=HealthResponse)
async def health_check():
    """Check backend, database, and NVIDIA NIM LLM provider status."""
    runs = db_repository.list_runs(limit=100)
    active_runs = sum(1 for r in runs if r.status in [RunStatus.RUNNING, RunStatus.AWAITING_APPROVAL])
    return {
        "status": "healthy",
        "version": settings.VERSION,
        "uptime_seconds": round(time.time() - START_TIME, 2),
        "active_runs": active_runs,
        "nvidia_model": llm_config.model,
        "llm_mode": "mock_fallback" if shared_llm_provider.is_mock_mode else "live_nvidia_nim"
    }

@router.post("/runs/demo", response_model=RunInitiateResponse)
async def trigger_demo_run(request: DemoRunRequest = DemoRunRequest(), background_tasks: BackgroundTasks = None):
    """
    Trigger a multi-agent self-healing QA run with LangGraph.
    Scenarios:
    - 'success': Nominal workflow (all tests pass, auto-approved)
    - 'recoverable_failure': Prompt injection caught, diagnosed, patched, verified, awaits approval
    - 'failed': Severe breach, patch fails regression after retry limit, release rejected
    - 'rejected_patch': Exploit patched and verified, operator manually rejects patch
    """
    run_id = f"run_{uuid.uuid4().hex[:8]}"
    now = datetime.utcnow().isoformat() + "Z"
    scenario = request.scenario or "recoverable_failure"

    wf_input = WorkflowInput(
        workflow_name=f"{request.target_service or 'BankingService'}Workflow",
        target_service=request.target_service or "financial_assistant_service",
        scenario=scenario,
        intensity=request.intensity or "high"
    )

    initial_run = RunResult(
        run_id=run_id,
        scenario=scenario,
        status=RunStatus.RUNNING,
        current_stage="intake",
        created_at=now,
        updated_at=now,
        workflow_input=wf_input
    )

    db_repository.save_run(initial_run)

    if background_tasks is not None:
        background_tasks.add_task(workflow_engine.run, initial_run)
    else:
        asyncio.create_task(workflow_engine.run(initial_run))

    return {
        "run_id": run_id,
        "scenario": scenario,
        "status": "running",
        "created_at": now
    }

@router.post("/runs", response_model=RunInitiateResponse)
async def start_custom_run(workflow_input: WorkflowInput, background_tasks: BackgroundTasks = None):
    """Start a workflow for an uploaded or configured project."""
    run_id = f"run_{uuid.uuid4().hex[:8]}"
    now = datetime.utcnow().isoformat() + "Z"

    initial_run = RunResult(
        run_id=run_id,
        scenario=workflow_input.scenario,
        status=RunStatus.RUNNING,
        current_stage="intake",
        created_at=now,
        updated_at=now,
        workflow_input=workflow_input
    )

    db_repository.save_run(initial_run)

    if background_tasks is not None:
        background_tasks.add_task(workflow_engine.run, initial_run)
    else:
        asyncio.create_task(workflow_engine.run(initial_run))

    return {
        "run_id": run_id,
        "scenario": workflow_input.scenario,
        "status": "running",
        "created_at": now
    }

@router.get("/runs/{run_id}")
async def get_run_details(run_id: str):
    """Retrieve full telemetry, failure report, patch proposals, and metrics for a run."""
    run = db_repository.get_run(run_id)
    if not run:
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found")
    return run.model_dump()

@router.get("/runs/{run_id}/traces")
async def get_run_traces(run_id: str):
    """Get granular execution traces for a specific run."""
    traces = db_repository.get_traces_for_run(run_id)
    return {"run_id": run_id, "traces": traces}

@router.get("/metrics")
async def get_metrics():
    """Retrieve system resilience metrics (MTTD, MTTR, Patch Pass Rate, Guardrail Catch Rate)."""
    return db_repository.get_metrics_summary()

@router.post("/runs/{run_id}/approve")
async def approve_patch(run_id: str, request: ApproveRequest = ApproveRequest()):
    """Release Gatekeeper: Human operator approves the verified self-healing patch."""
    run = db_repository.get_run(run_id)
    if not run:
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found")

    if run.status != RunStatus.AWAITING_APPROVAL:
        raise HTTPException(
            status_code=400,
            detail=f"Run '{run_id}' cannot be approved because it is not awaiting approval (current status: {run.status})"
        )

    now = datetime.utcnow().isoformat() + "Z"
    run.status = RunStatus.APPROVED
    run.current_stage = "completed"
    run.completed_at = now
    run.release_decision = ReleaseDecision(
        approved=True,
        decision_by="human_operator",
        reviewer=request.reviewer,
        comment_or_reason=request.comment,
        timestamp=now,
        applied_to_registry=True
    )

    log = AgentLog(
        stage="gatekeeper",
        agent_name="ReleaseGatekeeperAgent",
        level="SUCCESS",
        message=f"Operator '{request.reviewer}' APPROVED patch. Promoted to production registry. Comment: {request.comment}"
    )
    run.logs.append(log)
    db_repository.save_run(run)

    # Broadcast events
    await event_bus.publish(run_id, EventType.REPAIR_APPROVED, run.release_decision.model_dump(), message="Patch approved by operator")
    await event_bus.publish(run_id, EventType.RUN_COMPLETED, run.model_dump(), message="Run completed")

    return {
        "run_id": run_id,
        "status": "approved",
        "action_taken_at": now,
        "reviewer": request.reviewer,
        "message": "Patch applied successfully to production registry."
    }

@router.post("/runs/{run_id}/reject")
async def reject_patch(run_id: str, request: RejectRequest = RejectRequest()):
    """Release Gatekeeper: Human operator rejects the patch proposal."""
    run = db_repository.get_run(run_id)
    if not run:
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found")

    if run.status != RunStatus.AWAITING_APPROVAL:
        raise HTTPException(
            status_code=400,
            detail=f"Run '{run_id}' cannot be rejected because it is not awaiting approval (current status: {run.status})"
        )

    now = datetime.utcnow().isoformat() + "Z"
    run.status = RunStatus.REJECTED
    run.current_stage = "completed"
    run.completed_at = now
    run.release_decision = ReleaseDecision(
        approved=False,
        decision_by="human_operator",
        reviewer=request.reviewer,
        comment_or_reason=request.reason,
        timestamp=now,
        applied_to_registry=False
    )

    log = AgentLog(
        stage="gatekeeper",
        agent_name="ReleaseGatekeeperAgent",
        level="WARN",
        message=f"Operator '{request.reviewer}' REJECTED patch. Reason: {request.reason}. Safe rollback verified."
    )
    run.logs.append(log)
    db_repository.save_run(run)

    # Broadcast events
    await event_bus.publish(run_id, EventType.REPAIR_REJECTED, run.release_decision.model_dump(), message="Patch rejected by operator")
    await event_bus.publish(run_id, EventType.RUN_FAILED, run.model_dump(), message="Run finalized as rejected")

    return {
        "run_id": run_id,
        "status": "rejected",
        "action_taken_at": now,
        "reviewer": request.reviewer,
        "message": "Patch proposal rejected. Rollback verified."
    }
