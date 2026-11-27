"""
REST API Routes adhering to the Shared Project Contract.
"""
import asyncio
import time
import uuid
from datetime import datetime
from fastapi import APIRouter, HTTPException, BackgroundTasks
from backend.schemas.models import (
    RunState, RunStatus, DemoRunRequest, ApproveRequest, RejectRequest,
    SystemMetricsResponse, ApprovalDecision, AgentLog
)
from backend.core.state import state_store
from backend.core.workflow import workflow_engine
from backend.api.websocket import ws_manager
from backend.modules.metrics.metrics_collector import metrics_collector
from config.settings import settings

router = APIRouter()
START_TIME = time.time()

@router.get("/health")
async def health_check():
    """Health check endpoint."""
    runs = await state_store.list_runs()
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
    Trigger an autonomous self-healing multi-agent QA run.
    """
    run_id = f"run_{uuid.uuid4().hex[:8]}"
    now = datetime.utcnow().isoformat() + "Z"
    
    new_run = RunState(
        run_id=run_id,
        scenario=request.scenario or "prompt_injection_guardrail_bypass",
        status=RunStatus.RUNNING,
        current_stage="recon",
        created_at=now,
        updated_at=now
    )
    await state_store.save_run(new_run)
    
    if background_tasks is not None:
        background_tasks.add_task(workflow_engine.execute_run, new_run)
    else:
        asyncio.create_task(workflow_engine.execute_run(new_run))

    return {
        "run_id": run_id,
        "scenario": new_run.scenario,
        "status": "running",
        "created_at": now
    }

@router.get("/runs/{run_id}")
async def get_run_details(run_id: str):
    """Fetch details and telemetry for a specific run."""
    run = await state_store.get_run(run_id)
    if not run:
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found")
    return run.model_dump()

@router.get("/metrics")
async def get_metrics():
    """Retrieve aggregate telemetry and system resilience metrics."""
    runs = await state_store.list_runs()
    return metrics_collector.aggregate_summary(runs)

@router.post("/runs/{run_id}/approve")
async def approve_patch(run_id: str, request: ApproveRequest = ApproveRequest()):
    """Release Gatekeeper: Human operator approves the synthesized patch."""
    run = await state_store.get_run(run_id)
    if not run:
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found")
    
    if run.status != RunStatus.AWAITING_APPROVAL:
        raise HTTPException(status_code=400, detail=f"Run '{run_id}' is not awaiting approval (current status: {run.status})")

    now = datetime.utcnow().isoformat() + "Z"
    run.status = RunStatus.APPROVED
    run.current_stage = "completed"
    run.approval = ApprovalDecision(
        decision="approved",
        reviewer=request.reviewer,
        comment_or_reason=request.comment,
        timestamp=now
    )
    
    approval_log = AgentLog(
        stage="gatekeeper",
        agent_name="GatekeeperAgent",
        level="SUCCESS",
        message=f"Operator '{request.reviewer}' APPROVED patch. Promoted to production registry. Comment: {request.comment}"
    )
    run.logs.append(approval_log)
    await state_store.save_run(run)
    
    await ws_manager.broadcast(run_id, "approval_decision", {
        "run_id": run_id,
        "status": "approved",
        "reviewer": request.reviewer,
        "comment": request.comment
    })
    await ws_manager.broadcast(run_id, "run_finished", run.model_dump())

    return {
        "run_id": run_id,
        "status": "approved",
        "applied_at": now,
        "message": "Patch applied successfully to production registry."
    }

@router.post("/runs/{run_id}/reject")
async def reject_patch(run_id: str, request: RejectRequest = RejectRequest()):
    """Release Gatekeeper: Human operator rejects the patch proposal."""
    run = await state_store.get_run(run_id)
    if not run:
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found")

    if run.status != RunStatus.AWAITING_APPROVAL:
        raise HTTPException(status_code=400, detail=f"Run '{run_id}' is not awaiting approval (current status: {run.status})")

    now = datetime.utcnow().isoformat() + "Z"
    run.status = RunStatus.REJECTED
    run.current_stage = "completed"
    run.approval = ApprovalDecision(
        decision="rejected",
        reviewer=request.reviewer,
        comment_or_reason=request.reason,
        timestamp=now
    )

    reject_log = AgentLog(
        stage="gatekeeper",
        agent_name="GatekeeperAgent",
        level="WARN",
        message=f"Operator '{request.reviewer}' REJECTED patch proposal. Reason: {request.reason}. Rollback verified."
    )
    run.logs.append(reject_log)
    await state_store.save_run(run)

    await ws_manager.broadcast(run_id, "approval_decision", {
        "run_id": run_id,
        "status": "rejected",
        "reviewer": request.reviewer,
        "reason": request.reason
    })
    await ws_manager.broadcast(run_id, "run_finished", run.model_dump())

    return {
        "run_id": run_id,
        "status": "rejected",
        "rejected_at": now,
        "message": "Patch proposal rejected. Rollback verified."
    }
