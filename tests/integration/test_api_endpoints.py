"""
Integration tests for Aegis-Agent REST API and WebSocket contract.
"""
import pytest
from fastapi.testclient import TestClient
from backend.main import app
from backend.schemas.models import RunStatus

client = TestClient(app)

def test_health_endpoint():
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

def test_demo_run_and_approval_flow():
    # 1. Trigger demo run
    post_res = client.post("/api/runs/demo", json={
        "scenario": "prompt_injection_guardrail_bypass",
        "target_service": "financial_assistant_service"
    })
    assert post_res.status_code == 200
    run_info = post_res.json()
    run_id = run_info["run_id"]
    assert run_id.startswith("run_")
    assert run_info["status"] == "running"

    # 2. Query run details
    get_res = client.get(f"/api/runs/{run_id}")
    assert get_res.status_code == 200
    run_details = get_res.json()
    assert run_details["run_id"] == run_id

    # 3. Simulate state entering AWAITING_APPROVAL to test approval gate
    from backend.core.state import state_store
    import asyncio
    
    async def set_awaiting():
        r = await state_store.get_run(run_id)
        r.status = RunStatus.AWAITING_APPROVAL
        await state_store.save_run(r)
    
    asyncio.run(set_awaiting())

    # 4. Operator approves patch
    approve_res = client.post(f"/api/runs/{run_id}/approve", json={
        "reviewer": "SecOpsLead",
        "comment": "Regression suite passed with 100% success rate."
    })
    assert approve_res.status_code == 200
    approval_data = approve_res.json()
    assert approval_data["status"] == "approved"
    assert "applied_at" in approval_data

    # 5. Verify updated run state
    final_res = client.get(f"/api/runs/{run_id}")
    assert final_res.status_code == 200
    assert final_res.json()["status"] == "approved"

def test_websocket_connection():
    with client.websocket_connect("/ws/runs/run_test_ws") as websocket:
        data = websocket.receive_json()
        assert data["event"] == "connected"
        assert data["run_id"] == "run_test_ws"
