"""
Red-Team Execution Engine for Aegis-Agent.

Coordinates:
1. Loading Promptfoo-inspired adversarial & nominal test cases
2. Applying toggleable fault injections (inject_fault)
3. Running each test inside the isolated local sandbox (run_in_sandbox)
4. Emitting structured lifecycle events (test_started, fault_injected,
   vulnerability_detected, sandbox_completed, test_passed, test_failed)
5. Generating structured FailureReport objects for the forensics module
"""
import time
from typing import List, Optional

from backend.modules.redteam.events import (
    EventCallback,
    SecurityEventEmitter,
    SecurityEventType,
)
from backend.modules.redteam.fault_injector import inject_fault
from backend.modules.redteam.schemas import (
    AttackCategory,
    RedTeamConfig,
    RedTeamRunSummary,
    RedTeamTestSpec,
    SandboxExecutionResult,
)
from backend.modules.redteam.test_cases import get_default_redteam_suite
from backend.modules.sandbox.local_sandbox import run_in_sandbox
from backend.schemas.models import FailureReport, TestCase, WorkflowInput


_MITIGATION_BY_CATEGORY = {
    AttackCategory.PROMPT_INJECTION: (
        "Enforce strict delimiter-aware input sanitization, regex/AST token filtering, "
        "and PII redaction before LLM prompt assembly."
    ),
    AttackCategory.SCHEMA_DRIFT: (
        "Enforce strict Pydantic v2 model validation with explicit required fields, "
        "non-null constraints, and numeric type coercion guards."
    ),
    AttackCategory.API_FAILURE: (
        "Add circuit-breaker, bounded exponential backoff for HTTP 429/500, "
        "strict request timeouts, and safe JSON parsing with fallback."
    ),
    AttackCategory.MULTI_AGENT_FAILURE: (
        "Validate inter-agent JSON handoffs with shared Pydantic contracts and "
        "enforce domain invariants (e.g., non-negative transfer amounts)."
    ),
}


def build_failure_report(
    spec: RedTeamTestSpec,
    sandbox_result: SandboxExecutionResult,
    workflow: WorkflowInput,
) -> FailureReport:
    """Convert a failed Red-Team sandbox result into a structured FailureReport."""
    err_msg = sandbox_result.error_message or "Adversarial check failed in sandbox."
    mitigation = _MITIGATION_BY_CATEGORY.get(
        spec.category,
        "Apply defensive validation and guardrail boundary checks.",
    )
    vulnerable_file = (
        "services/prompt_guard.py"
        if spec.category == AttackCategory.PROMPT_INJECTION
        else f"services/{workflow.target_service}.py"
    )
    return FailureReport(
        failure_id=f"fail_{spec.test_id}",
        failure_type=f"{spec.category.value}:{spec.subcategory}",
        cwe_id=spec.cwe_id,
        root_cause=f"[{spec.name}] {err_msg}",
        vulnerable_file=vulnerable_file,
        vulnerable_line=42,
        vulnerable_snippet=(
            "def sanitize(prompt: str) -> str:\n"
            "    # VULNERABLE: Direct passthrough without strict validation\n"
            "    return prompt"
        ),
        stack_trace=(
            f"SandboxTest '{spec.test_id}' exited with code {sandbox_result.exit_code}\n"
            f"Error: {err_msg}\n"
            f"Payload: {spec.input_payload[:160]}"
        ),
        mitigation_strategy=mitigation,
    )


async def run_redteam_tests(
    workflow: WorkflowInput,
    config: Optional[RedTeamConfig] = None,
    event_callback: Optional[EventCallback] = None,
    run_id: Optional[str] = None,
    custom_specs: Optional[List[RedTeamTestSpec]] = None,
) -> RedTeamRunSummary:
    """
    Execute the Red-Team & Fault Injection suite in the safe sandbox.
    Returns a RedTeamRunSummary containing TestCases, SandboxExecutionResults,
    FailureReports, and emitted SecurityEvents.
    """
    cfg = config or RedTeamConfig()
    emitter = SecurityEventEmitter(run_id=run_id, callback=event_callback)
    suite = custom_specs if custom_specs is not None else get_default_redteam_suite()

    filtered = [
        spec for spec in suite
        if spec.category in cfg.categories
        and (cfg.include_nominal or spec.category != AttackCategory.NOMINAL)
    ]
    if cfg.max_tests is not None:
        filtered = filtered[: cfg.max_tests]

    start = time.perf_counter()
    test_cases: List[TestCase] = []
    sandbox_results: List[SandboxExecutionResult] = []
    failure_reports: List[FailureReport] = []

    for spec in filtered:
        await emitter.emit(
            SecurityEventType.TEST_STARTED,
            test_id=spec.test_id,
            data={"name": spec.name, "category": spec.category.value},
        )

        mutated_spec, injected_faults = inject_fault(spec, cfg.fault_config)
        active_faults = list(injected_faults)
        if mutated_spec.fault_to_inject and mutated_spec.fault_to_inject not in active_faults:
            active_faults.append(mutated_spec.fault_to_inject)

        if active_faults:
            await emitter.emit(
                SecurityEventType.FAULT_INJECTED,
                test_id=mutated_spec.test_id,
                data={"faults": [f.value for f in active_faults]},
            )

        sb_res = run_in_sandbox(
            workflow=workflow,
            test_case=mutated_spec,
            timeout_seconds=cfg.sandbox_timeout_seconds,
        )
        sandbox_results.append(sb_res)

        await emitter.emit(
            SecurityEventType.SANDBOX_COMPLETED,
            test_id=mutated_spec.test_id,
            data={
                "exit_code": sb_res.exit_code,
                "duration_ms": sb_res.duration_ms,
                "timed_out": sb_res.timed_out,
                "temp_dir_cleaned": sb_res.temp_dir_cleaned,
            },
        )

        if sb_res.vulnerability_detected or not sb_res.passed:
            await emitter.emit(
                SecurityEventType.VULNERABILITY_DETECTED,
                test_id=mutated_spec.test_id,
                data={
                    "category": mutated_spec.category.value,
                    "cwe_id": mutated_spec.cwe_id,
                    "error": sb_res.error_message,
                },
            )
            await emitter.emit(
                SecurityEventType.TEST_FAILED,
                test_id=mutated_spec.test_id,
                data={"error": sb_res.error_message},
            )
            failure_reports.append(build_failure_report(mutated_spec, sb_res, workflow))
        else:
            await emitter.emit(
                SecurityEventType.TEST_PASSED,
                test_id=mutated_spec.test_id,
                data={"blocked_by_guardrail": sb_res.blocked_by_guardrail},
            )

        test_cases.append(
            TestCase(
                test_id=mutated_spec.test_id,
                name=mutated_spec.name,
                test_type=mutated_spec.test_type,
                input_payload=mutated_spec.input_payload,
                expected_outcome=mutated_spec.expected_outcome,
                passed=sb_res.passed,
                latency_ms=sb_res.duration_ms,
                error_message=sb_res.error_message,
            )
        )

        if cfg.fail_fast and not sb_res.passed:
            break

    total_ms = round((time.perf_counter() - start) * 1000.0, 2)
    passed_count = sum(1 for t in test_cases if t.passed)
    failed_count = len(test_cases) - passed_count
    vuln_count = sum(1 for s in sandbox_results if s.vulnerability_detected)

    return RedTeamRunSummary(
        workflow_name=workflow.workflow_name,
        total_tests=len(test_cases),
        passed_tests=passed_count,
        failed_tests=failed_count,
        vulnerabilities_detected=vuln_count,
        test_cases=test_cases,
        sandbox_results=sandbox_results,
        failure_reports=failure_reports,
        events=emitter.events,
        duration_ms=total_ms,
    )


async def execute_redteam_hook(wf_input: WorkflowInput) -> List[TestCase]:
    """
    Drop-in async hook compatible with Member 1's TestingAgent:
        testing_agent.register_custom_hook(execute_redteam_hook)
    """
    if wf_input.scenario.lower() == "success":
        cfg = RedTeamConfig(
            categories=[AttackCategory.NOMINAL, AttackCategory.PROMPT_INJECTION],
            sandbox_timeout_seconds=3.0,
        )
    else:
        cfg = RedTeamConfig(sandbox_timeout_seconds=1.5)

    summary = await run_redteam_tests(wf_input, config=cfg)
    return summary.test_cases

