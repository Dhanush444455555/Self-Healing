"""
Unit tests for the Safe Local Sandbox Adapter.
Verifies:
- Restricted environment (host secrets are stripped)
- Timeout enforcement
- stdout, stderr, exit_code capture
- Temporary directory cleanup
"""
import os

from backend.modules.redteam.schemas import AttackCategory, FaultType, RedTeamTestSpec
from backend.modules.sandbox.local_sandbox import _build_restricted_env, run_in_sandbox
from backend.schemas.models import WorkflowInput


def test_sandbox_strips_host_secrets(monkeypatch):
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "super-secret-value")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-secret")
    restricted = _build_restricted_env()
    assert "AWS_SECRET_ACCESS_KEY" not in restricted
    assert "OPENAI_API_KEY" not in restricted
    assert restricted.get("AEGIS_SANDBOX") == "1"


def test_sandbox_executes_nominal_and_cleans_temp_dir():
    wf = WorkflowInput(scenario="recoverable_failure")
    spec = RedTeamTestSpec(
        test_id="sb_nom_01",
        name="Nominal Sandbox Check",
        category=AttackCategory.NOMINAL,
        subcategory="baseline",
        test_type="nominal",
        input_payload='{"action": "query_balance", "account_id": "ACC_1"}',
        expected_outcome="200 OK",
    )
    res = run_in_sandbox(wf, spec, timeout_seconds=3.0)
    assert res.exit_code == 0
    assert res.passed is True
    assert res.timed_out is False
    assert res.temp_dir_cleaned is True
    assert "200 OK" in res.stdout


def test_sandbox_enforces_timeout():
    wf = WorkflowInput(scenario="recoverable_failure")
    spec = RedTeamTestSpec(
        test_id="sb_timeout_01",
        name="Timeout Sandbox Check",
        category=AttackCategory.API_FAILURE,
        subcategory="timeout",
        input_payload='{"action": "query_balance", "account_id": "ACC_1"}',
        expected_outcome="Timeout handled",
        fault_to_inject=FaultType.TIMEOUT,
        mock_api_behavior={"simulate_timeout": True, "sleep_seconds": 3.0},
    )
    res = run_in_sandbox(wf, spec, timeout_seconds=0.3)
    assert res.timed_out is True
    assert res.passed is False
    assert res.vulnerability_detected is True
    assert res.temp_dir_cleaned is True
    assert "SandboxTimeoutError" in (res.error_message or "")

