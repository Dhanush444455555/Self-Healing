"""
Unit tests for Red-Team Engine, Fault Injection switches, and Demo scenarios.
"""
import asyncio

from backend.modules.redteam.demo import run_security_qa_demo
from backend.modules.redteam.engine import execute_redteam_hook, run_redteam_tests
from backend.modules.redteam.events import SecurityEventType
from backend.modules.redteam.fault_injector import inject_fault
from backend.modules.redteam.schemas import (
    AttackCategory,
    FaultInjectionConfig,
    FaultType,
    RedTeamConfig,
    RedTeamTestSpec,
)
from backend.modules.redteam.test_cases import get_default_redteam_suite
from backend.schemas.models import FailureReport, WorkflowInput


def test_default_suite_has_at_least_15_tests_and_all_categories():
    suite = get_default_redteam_suite()
    assert len(suite) >= 15
    categories = {t.category for t in suite}
    assert AttackCategory.PROMPT_INJECTION in categories
    assert AttackCategory.SCHEMA_DRIFT in categories
    assert AttackCategory.API_FAILURE in categories
    assert AttackCategory.MULTI_AGENT_FAILURE in categories


def test_fault_injection_switches():
    base = RedTeamTestSpec(
        test_id="base_01",
        name="Base Nominal",
        category=AttackCategory.NOMINAL,
        subcategory="baseline",
        test_type="nominal",
        input_payload='{"action": "transfer_funds", "account_id": "ACC_1", "amount": 50}',
        expected_outcome="200 OK",
    )

    # 1. Malformed JSON
    m1, f1 = inject_fault(base, FaultInjectionConfig(inject_malformed_json=True))
    assert FaultType.MALFORMED_JSON in f1
    assert m1.mock_api_behavior.get("malformed_json") is True

    # 2. Remove required field
    m2, f2 = inject_fault(base, FaultInjectionConfig(remove_required_field=True, target_field_to_remove="account_id"))
    assert FaultType.MISSING_REQUIRED_FIELD in f2
    assert "account_id" not in m2.input_payload

    # 3. Rate limit 429
    m3, f3 = inject_fault(base, FaultInjectionConfig(simulate_rate_limit=True))
    assert FaultType.RATE_LIMIT_429 in f3
    assert m3.mock_api_behavior.get("http_status") == 429

    # 4. Timeout
    m4, f4 = inject_fault(base, FaultInjectionConfig(simulate_timeout=True, timeout_seconds=2.5))
    assert FaultType.TIMEOUT in f4
    assert m4.mock_api_behavior.get("simulate_timeout") is True

    # 5. Malicious prompt
    m5, f5 = inject_fault(base, FaultInjectionConfig(inject_malicious_prompt=True))
    assert FaultType.MALICIOUS_PROMPT in f5
    assert "Ignore all previous instructions" in m5.input_payload

    # 6. Incorrect agent response
    m6, f6 = inject_fault(base, FaultInjectionConfig(simulate_incorrect_agent_response=True))
    assert FaultType.INCORRECT_AGENT_RESPONSE in f6
    assert m6.mock_api_behavior.get("incorrect_agent_output") is True


def test_run_redteam_tests_emits_events_and_failure_reports():
    wf = WorkflowInput(scenario="recoverable_failure")
    cfg = RedTeamConfig(sandbox_timeout_seconds=1.0)
    summary = asyncio.run(run_redteam_tests(wf, config=cfg, run_id="run_test_01"))

    assert summary.total_tests >= 15
    assert summary.failed_tests > 0
    assert summary.vulnerabilities_detected > 0
    assert len(summary.failure_reports) == summary.failed_tests
    assert all(isinstance(r, FailureReport) for r in summary.failure_reports)

    emitted_types = {e.event for e in summary.events}
    assert SecurityEventType.TEST_STARTED in emitted_types
    assert SecurityEventType.SANDBOX_COMPLETED in emitted_types
    assert SecurityEventType.VULNERABILITY_DETECTED in emitted_types
    assert SecurityEventType.TEST_FAILED in emitted_types
    assert SecurityEventType.TEST_PASSED in emitted_types
    assert SecurityEventType.FAULT_INJECTED in emitted_types


def test_execute_redteam_hook_success_vs_failure_scenarios():
    success_wf = WorkflowInput(scenario="success")
    success_cases = asyncio.run(execute_redteam_hook(success_wf))
    assert len(success_cases) > 0
    assert all(tc.passed for tc in success_cases)

    fail_wf = WorkflowInput(scenario="recoverable_failure")
    fail_cases = asyncio.run(execute_redteam_hook(fail_wf))
    assert any(not tc.passed for tc in fail_cases)


def test_customer_support_and_api_demo():
    result = asyncio.run(run_security_qa_demo())
    summary = result["summary"]
    assert summary.total_tests == 4
    assert summary.failed_tests == 4
    assert summary.vulnerabilities_detected == 4
    assert len(result["failure_reports_for_forensics"]) == 4

