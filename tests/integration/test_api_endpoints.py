"""
Comprehensive Integration Tests for Aegis-Agent LangGraph Orchestration & API Contract.
Tests all 4 required deterministic demo scenarios:
1. Successful nominal workflow
2. Recoverable failure (Prompt Injection -> Patch -> Regression verified -> Operator Approved)
3. Unrecoverable failure (Fails twice -> Rejected by gatekeeper limit)
4. Rejected patch (Operator rejects patch)
"""
import pytest
import asyncio
from fastapi.testclient import TestClient
from backend.main import app
from backend.services.database import db_service
from backend.schemas.models import RunStatus

client = TestClient(app)

def test_health_check():
    response = client.get("/api/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert "version" in data
    assert "uptime_seconds" in data
    assert "active_runs" in data

def test_metrics_endpoint():
    response = client.get("/api/metrics")
    assert response.status_code == 200
    data = response.json()
    assert "total_runs" in data
    assert "mean_time_to_detect_ms" in data
    assert "mean_time_to_remediate_ms" in data
    assert "patch_pass_rate" in data
    assert "guardrail_catch_rate" in data

def test_websocket_stream():
    with client.websocket_connect("/ws/runs/run_test_ws_001") as ws:
        msg = ws.receive_json()
        assert msg["event"] == "connected"
        assert msg["run_id"] == "run_test_ws_001"

@pytest.mark.asyncio
async def test_demo_scenario_success():
    """Scenario 1: Nominal success workflow (all tests pass, auto-approved)"""
    from backend.core.workflow import workflow_engine
    from backend.schemas.models import RunResult, WorkflowInput
    from datetime import datetime

    run_id = "test_run_success"
    now = datetime.utcnow().isoformat() + "Z"
    run = RunResult(
        run_id=run_id,
        scenario="success",
        status=RunStatus.RUNNING,
        current_stage="intake",
        created_at=now,
        updated_at=now,
        workflow_input=WorkflowInput(scenario="success")
    )

    completed = await workflow_engine.run(run)
    assert completed.status == RunStatus.APPROVED
    assert completed.current_stage == "completed"
    assert completed.recon_result is not None
    assert completed.recon_result.attack_surface_score > 0
    assert len(completed.test_cases) > 0
    assert all(t.passed for t in completed.test_cases)
    assert completed.release_decision is not None
    assert completed.release_decision.approved is True

@pytest.mark.asyncio
async def test_demo_scenario_recoverable_failure_and_approval():
    """Scenario 2: Recoverable failure (Prompt injection -> Forensics -> Patch -> Regression verified -> Operator Approved)"""
    from backend.core.workflow import workflow_engine
    from backend.schemas.models import RunResult, WorkflowInput
    from datetime import datetime

    run_id = "test_run_recoverable"
    now = datetime.utcnow().isoformat() + "Z"
    run = RunResult(
        run_id=run_id,
        scenario="recoverable_failure",
        status=RunStatus.RUNNING,
        current_stage="intake",
        created_at=now,
        updated_at=now,
        workflow_input=WorkflowInput(scenario="recoverable_failure")
    )

    completed = await workflow_engine.run(run)
    # Must pause at awaiting approval
    assert completed.status == RunStatus.AWAITING_APPROVAL
    assert completed.failure_report is not None
    assert completed.failure_report.cwe_id.startswith("CWE-77")
    assert len(completed.patch_proposals) >= 1
    assert completed.regression_results[-1].verified is True

    # Test Operator Approval via API
    approve_res = client.post(f"/api/runs/{run_id}/approve", json={
        "reviewer": "SecLead",
        "comment": "Verified AST regression test passes."
    })
    assert approve_res.status_code == 200
    assert approve_res.json()["status"] == "approved"

    # Verify updated DB state
    db_run = await db_service.get_run(run_id)
    assert db_run.status == RunStatus.APPROVED
    assert db_run.release_decision.approved is True

@pytest.mark.asyncio
async def test_demo_scenario_failed_unrecoverable():
    """Scenario 3: Unrecoverable failure (Retries patch twice, fails regression twice -> Rejected by gatekeeper)"""
    from backend.core.workflow import workflow_engine
    from backend.schemas.models import RunResult, WorkflowInput
    from datetime import datetime

    run_id = "test_run_failed"
    now = datetime.utcnow().isoformat() + "Z"
    run = RunResult(
        run_id=run_id,
        scenario="failed",
        status=RunStatus.RUNNING,
        current_stage="intake",
        created_at=now,
        updated_at=now,
        workflow_input=WorkflowInput(scenario="failed")
    )

    completed = await workflow_engine.run(run)
    # Must be rejected because repair attempt limit (2) was hit
    assert completed.status == RunStatus.REJECTED
    assert completed.repair_attempts == 2
    assert len(completed.patch_proposals) == 2
    assert completed.release_decision is not None
    assert completed.release_decision.approved is False

@pytest.mark.asyncio
async def test_demo_scenario_rejected_patch():
    """Scenario 4: Operator manually rejects patch proposal"""
    from backend.core.workflow import workflow_engine
    from backend.schemas.models import RunResult, WorkflowInput
    from datetime import datetime

    run_id = "test_run_reject_op"
    now = datetime.utcnow().isoformat() + "Z"
    run = RunResult(
        run_id=run_id,
        scenario="rejected_patch",
        status=RunStatus.RUNNING,
        current_stage="intake",
        created_at=now,
        updated_at=now,
        workflow_input=WorkflowInput(scenario="rejected_patch")
    )

    completed = await workflow_engine.run(run)
    assert completed.status == RunStatus.AWAITING_APPROVAL

    # Operator Rejects
    reject_res = client.post(f"/api/runs/{run_id}/reject", json={
        "reviewer": "SecLead",
        "reason": "Policy requires manual audit of regex wrapper."
    })
    assert reject_res.status_code == 200
    assert reject_res.json()["status"] == "rejected"

    db_run = await db_service.get_run(run_id)
    assert db_run.status == RunStatus.REJECTED
    assert db_run.release_decision.approved is False
