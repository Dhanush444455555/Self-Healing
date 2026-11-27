"""
FastAPI Routes for Aegis-Agent.
Fully compliant with the Shared Project Contract and LangGraph Orchestrator.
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
from backend.services.database import db_service
from backend.core.workflow import workflow_engine
from backend.core.events import event_bus, EventType
from backend.core.config import settings

router = APIRouter()
START_TIME = time.time()

@router.get("/health")
async def health_check():
    """Health check endpoint."""
    runs = await db_service.list_runs(limit=100)
    active_runs = sum(1 for r in runs if r.status in [RunStatus.RUNNING, RunStatus.AWAITING_APPROVAL])
    return {
        "status": "healthy",
        "version": settings.VERSION,
        "uptime_seconds": round(time.time() - START_TIME, 2),
        "active_runs": active_runs
    }

@router.post("/runs/demo")
async def trigger_demo_run(request: DemoRunRequest = DemoRunRequest(), background_tasks: BackgroundTasks = None):
    """
    Trigger a multi-agent self-healing QA run with LangGraph.
    Scenarios supported:
    - 'success': Nominal workflow (all tests pass, auto-approved)
    - 'recoverable_failure': Prompt injection caught, diagnosed, patched, verified, awaits approval
    - 'failed': Severe breach, patch fails regression after 2 attempts, release rejected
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
    
    # Save initial run in database
    await db_service.save_run(initial_run)

    # Launch LangGraph orchestration in background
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

@router.get("/runs/{run_id}")
async def get_run_details(run_id: str):
    """Retrieve full telemetry, failure report, patch proposals, and metrics for a run."""
    run = await db_service.get_run(run_id)
    if not run:
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found")
    return run.model_dump()

@router.get("/metrics")
async def get_metrics():
    """Retrieve system resilience metrics (MTTD, MTTR, Patch Pass Rate, Guardrail Catch Rate)."""
    return await db_service.get_system_metrics()

@router.post("/runs/{run_id}/approve")
async def approve_patch(run_id: str, request: ApproveRequest = ApproveRequest()):
    """Release Gatekeeper: Human operator approves the verified self-healing patch."""
    run = await db_service.get_run(run_id)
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
    await db_service.save_run(run)

    # Broadcast events
    await event_bus.publish(run_id, EventType.RELEASE_APPROVED, run.release_decision.model_dump())
    await event_bus.publish(run_id, EventType.RUN_FINISHED, run.model_dump())

    return {
        "run_id": run_id,
        "status": "approved",
        "applied_at": now,
        "message": "Patch applied successfully to production registry."
    }

@router.post("/runs/{run_id}/reject")
async def reject_patch(run_id: str, request: RejectRequest = RejectRequest()):
    """Release Gatekeeper: Human operator rejects the patch proposal."""
    run = await db_service.get_run(run_id)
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
    await db_service.save_run(run)

    # Broadcast events
    await event_bus.publish(run_id, EventType.RELEASE_REJECTED, run.release_decision.model_dump())
    await event_bus.publish(run_id, EventType.RUN_FINISHED, run.model_dump())

    return {
        "run_id": run_id,
        "status": "rejected",
        "rejected_at": now,
        "message": "Patch proposal rejected. Rollback verified."
    }
