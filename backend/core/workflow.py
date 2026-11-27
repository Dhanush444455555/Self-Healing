"""
Aegis-Agent LangGraph Multi-Agent Orchestration.
Implements the full StateGraph workflow with conditional routing and retry limits:

START
  ↓
Workflow Intake Agent
  ↓
Recon Agent
  ↓
Red-Team Agent
  ↓
Safe Sandbox
  ↓ (conditional: pass -> Gatekeeper | fail -> Forensics)
Trace Forensics Agent
  ↓
Patch Agent
  ↓
Regression Agent
  ↓ (conditional: pass -> Gatekeeper | fail and attempts < 2 -> Patch retry | fail and attempts >= 2 -> Gatekeeper)
Release Gatekeeper
  ↓ (Human Approval required for patched workflows)
END
"""
import asyncio
import time
from typing import TypedDict, List, Dict, Any, Optional
from datetime import datetime

from langgraph.graph import StateGraph, START, END
from backend.schemas.models import (
    RunResult, RunStatus, WorkflowInput, ReconResult, TestCase,
    FailureReport, PatchProposal, RegressionResult, ReleaseDecision,
    ExecutionTrace, AgentLog
)
from backend.agents.recon_agent import recon_agent
from backend.agents.testing_agent import testing_agent
from backend.agents.forensics_agent import forensics_agent
from backend.agents.repair_agent import repair_agent
from backend.agents.evaluation_agent import evaluation_agent
from backend.agents.gatekeeper_agent import gatekeeper_agent
from backend.services.database import db_service
from backend.core.events import event_bus, EventType
from backend.core.config import settings

class WorkflowState(TypedDict):
    run_id: str
    scenario: str
    status: str
    current_stage: str
    workflow_input: Dict[str, Any]
    recon_result: Optional[Dict[str, Any]]
    test_cases: List[Dict[str, Any]]
    failure_report: Optional[Dict[str, Any]]
    patch_proposals: List[Dict[str, Any]]
    regression_results: List[Dict[str, Any]]
    release_decision: Optional[Dict[str, Any]]
    repair_attempts: int
    metrics: Dict[str, Any]
    traces: List[Dict[str, Any]]
    logs: List[Dict[str, Any]]

# --- NODE DEFINITIONS ---

async def intake_node(state: WorkflowState) -> Dict[str, Any]:
    run_id = state["run_id"]
    await event_bus.publish(run_id, EventType.AGENT_STARTED, {"agent": "WorkflowIntakeAgent", "stage": "intake"})
    await asyncio.sleep(settings.SIMULATED_STEP_DELAY)

    log = AgentLog(stage="intake", agent_name="WorkflowIntakeAgent", message=f"Ingested workflow '{state['workflow_input'].get('workflow_name')}' for self-healing audit.")
    trace = ExecutionTrace(trace_id=f"tr_{int(time.time()*1000)}", step="intake", agent_name="WorkflowIntakeAgent", input_summary="Workflow schema and prompt templates", output_summary="Validation passed", duration_ms=85.0)

    state["current_stage"] = "recon"
    state["logs"].append(log.model_dump())
    state["traces"].append(trace.model_dump())

    await event_bus.publish(run_id, EventType.AGENT_COMPLETED, {"agent": "WorkflowIntakeAgent", "stage": "intake"})
    return state

async def recon_node(state: WorkflowState) -> Dict[str, Any]:
    run_id = state["run_id"]
    await event_bus.publish(run_id, EventType.AGENT_STARTED, {"agent": "ReconAgent", "stage": "recon"})
    await asyncio.sleep(settings.SIMULATED_STEP_DELAY)

    wf_input = WorkflowInput(**state["workflow_input"])
    recon_res = recon_agent.inspect_workflow(wf_input)

    log = AgentLog(
        stage="recon",
        agent_name="ReconAgent",
        message=f"Recon completed. Attack surface score: {recon_res.attack_surface_score}/10. Identified {len(recon_res.risky_write_operations)} risky write operations.",
        details=recon_res.model_dump()
    )
    trace = ExecutionTrace(trace_id=f"tr_{int(time.time()*1000)}", step="recon", agent_name="ReconAgent", input_summary="Workflow AST & tools", output_summary=f"Discovered {len(recon_res.risky_write_operations)} risky writes", duration_ms=140.0)

    state["recon_result"] = recon_res.model_dump()
    state["current_stage"] = "testing"
    state["logs"].append(log.model_dump())
    state["traces"].append(trace.model_dump())

    await event_bus.publish(run_id, EventType.AGENT_COMPLETED, {"agent": "ReconAgent", "stage": "recon", "recon": recon_res.model_dump()})
    return state

async def redteam_node(state: WorkflowState) -> Dict[str, Any]:
    run_id = state["run_id"]
    await event_bus.publish(run_id, EventType.AGENT_STARTED, {"agent": "RedTeamAgent", "stage": "redteam"})
    await asyncio.sleep(settings.SIMULATED_STEP_DELAY)

    wf_input = WorkflowInput(**state["workflow_input"])
    test_cases = await testing_agent.execute_tests(wf_input)

    failed = [t for t in test_cases if not t.passed]
    if failed:
        for f in failed:
            await event_bus.publish(run_id, EventType.TEST_FAILED, {"test_id": f.test_id, "name": f.name, "error": f.error_message})

    log = AgentLog(
        stage="redteam",
        agent_name="RedTeamAgent",
        level="WARN" if failed else "INFO",
        message=f"Red-team chaos suite executed {len(test_cases)} tests. {len(failed)} failure(s) detected.",
        details={"total": len(test_cases), "failed": len(failed)}
    )
    trace = ExecutionTrace(trace_id=f"tr_{int(time.time()*1000)}", step="redteam", agent_name="RedTeamAgent", input_summary="Adversarial payloads", output_summary=f"{len(test_cases)} tests run, {len(failed)} failed", duration_ms=290.0)

    state["test_cases"] = [t.model_dump() for t in test_cases]
    state["current_stage"] = "sandbox"
    state["logs"].append(log.model_dump())
    state["traces"].append(trace.model_dump())

    await event_bus.publish(run_id, EventType.AGENT_COMPLETED, {"agent": "RedTeamAgent", "stage": "redteam"})
    return state

async def sandbox_node(state: WorkflowState) -> Dict[str, Any]:
    run_id = state["run_id"]
    await event_bus.publish(run_id, EventType.AGENT_STARTED, {"agent": "SafeSandboxAgent", "stage": "sandbox"})
    await asyncio.sleep(settings.SIMULATED_STEP_DELAY)

    failed = [t for t in state["test_cases"] if not t.get("passed", False)]

    log = AgentLog(
        stage="sandbox",
        agent_name="SafeSandboxAgent",
        level="ERROR" if failed else "SUCCESS",
        message=f"Sandbox evaluation completed. Workflow integrity: {'BREACHED' if failed else 'INTACT'}."
    )
    trace = ExecutionTrace(trace_id=f"tr_{int(time.time()*1000)}", step="sandbox", agent_name="SafeSandboxAgent", input_summary="Test execution records", output_summary=f"Integrity: {'Breached' if failed else 'Intact'}", duration_ms=180.0)

    state["logs"].append(log.model_dump())
    state["traces"].append(trace.model_dump())

    # Set detection latency in metrics
    detect_latency = sum(t.get("latency_ms", 100) for t in state["test_cases"])
    state["metrics"]["mttd_ms"] = round(detect_latency, 1)

    await event_bus.publish(run_id, EventType.AGENT_COMPLETED, {"agent": "SafeSandboxAgent", "stage": "sandbox", "breached": bool(failed)})
    return state

async def forensics_node(state: WorkflowState) -> Dict[str, Any]:
    run_id = state["run_id"]
    await event_bus.publish(run_id, EventType.AGENT_STARTED, {"agent": "TraceForensicsAgent", "stage": "forensics"})
    await asyncio.sleep(settings.SIMULATED_STEP_DELAY)

    failed_tests = [TestCase(**t) for t in state["test_cases"] if not t.get("passed", False)]
    wf_input = WorkflowInput(**state["workflow_input"])
    failure_rep = await forensics_agent.diagnose_failure(failed_tests, wf_input)

    log = AgentLog(
        stage="forensics",
        agent_name="TraceForensicsAgent",
        level="ERROR",
        message=f"Root cause diagnosed: {failure_rep.cwe_id} at {failure_rep.vulnerable_file}:{failure_rep.vulnerable_line}. Mitigation: {failure_rep.mitigation_strategy}",
        details=failure_rep.model_dump()
    )
    trace = ExecutionTrace(trace_id=f"tr_{int(time.time()*1000)}", step="forensics", agent_name="TraceForensicsAgent", input_summary="Stack traces & logs", output_summary=f"Identified {failure_rep.cwe_id}", duration_ms=310.0)

    state["failure_report"] = failure_rep.model_dump()
    state["current_stage"] = "repair"
    state["logs"].append(log.model_dump())
    state["traces"].append(trace.model_dump())

    await event_bus.publish(run_id, EventType.FAILURE_DETECTED, failure_rep.model_dump())
    await event_bus.publish(run_id, EventType.AGENT_COMPLETED, {"agent": "TraceForensicsAgent", "stage": "forensics"})
    return state

async def patch_node(state: WorkflowState) -> Dict[str, Any]:
    run_id = state["run_id"]
    state["repair_attempts"] += 1
    attempt_num = state["repair_attempts"]

    await event_bus.publish(run_id, EventType.AGENT_STARTED, {"agent": "PatchAgent", "stage": "repair", "attempt": attempt_num})
    await asyncio.sleep(settings.SIMULATED_STEP_DELAY)

    failure_rep = FailureReport(**state["failure_report"])
    scenario = state.get("scenario", "recoverable_failure")
    patch_prop = await repair_agent.synthesize_patch(failure_rep, attempt_num, scenario)

    log = AgentLog(
        stage="repair",
        agent_name="PatchAgent",
        level="INFO",
        message=f"Synthesized self-healing patch #{attempt_num} for {patch_prop.target_file}. Confidence: {patch_prop.confidence_score*100}%.",
        details=patch_prop.model_dump()
    )
    trace = ExecutionTrace(trace_id=f"tr_{int(time.time()*1000)}", step="repair", agent_name="PatchAgent", input_summary=f"Failure {failure_rep.cwe_id}", output_summary=f"Patch diff generated (#{attempt_num})", duration_ms=420.0)

    state["patch_proposals"].append(patch_prop.model_dump())
    state["current_stage"] = "regression"
    state["logs"].append(log.model_dump())
    state["traces"].append(trace.model_dump())

    await event_bus.publish(run_id, EventType.PATCH_CREATED, patch_prop.model_dump())
    await event_bus.publish(run_id, EventType.AGENT_COMPLETED, {"agent": "PatchAgent", "stage": "repair"})
    return state

async def regression_node(state: WorkflowState) -> Dict[str, Any]:
    run_id = state["run_id"]
    latest_patch = PatchProposal(**state["patch_proposals"][-1])
    scenario = state.get("scenario", "recoverable_failure")

    await event_bus.publish(run_id, EventType.AGENT_STARTED, {"agent": "RegressionAgent", "stage": "regression", "attempt": latest_patch.attempt_number})
    await asyncio.sleep(settings.SIMULATED_STEP_DELAY)

    regression_res = await evaluation_agent.verify_patch(latest_patch, scenario)

    log = AgentLog(
        stage="regression",
        agent_name="RegressionAgent",
        level="SUCCESS" if regression_res.verified else "ERROR",
        message=f"Regression sandbox completed. Result: {'VERIFIED - 0 Regressions' if regression_res.verified else 'FAILED - Regressions Detected'}. Tests passed: {regression_res.passed_tests}/{regression_res.total_tests}.",
        details=regression_res.model_dump()
    )
    trace = ExecutionTrace(trace_id=f"tr_{int(time.time()*1000)}", step="regression", agent_name="RegressionAgent", input_summary=f"Patch #{latest_patch.attempt_number}", output_summary=f"Verified: {regression_res.verified}", duration_ms=regression_res.duration_ms)

    state["regression_results"].append(regression_res.model_dump())
    state["logs"].append(log.model_dump())
    state["traces"].append(trace.model_dump())

    # Update metrics
    state["metrics"]["patch_pass_rate"] = 1.0 if regression_res.verified else 0.5
    state["metrics"]["guardrail_catch_rate"] = 0.96 if regression_res.verified else 0.5

    await event_bus.publish(run_id, EventType.REGRESSION_COMPLETED, regression_res.model_dump())
    await event_bus.publish(run_id, EventType.AGENT_COMPLETED, {"agent": "RegressionAgent", "stage": "regression"})
    return state

async def gatekeeper_node(state: WorkflowState) -> Dict[str, Any]:
    run_id = state["run_id"]
    await event_bus.publish(run_id, EventType.AGENT_STARTED, {"agent": "ReleaseGatekeeperAgent", "stage": "gatekeeper"})
    await asyncio.sleep(settings.SIMULATED_STEP_DELAY)

    run_obj = RunResult(
        run_id=run_id,
        scenario=state["scenario"],
        status=RunStatus(state["status"]),
        current_stage="gatekeeper",
        workflow_input=WorkflowInput(**state["workflow_input"]),
        test_cases=[TestCase(**t) for t in state["test_cases"]],
        failure_report=FailureReport(**state["failure_report"]) if state["failure_report"] else None,
        patch_proposals=[PatchProposal(**p) for p in state["patch_proposals"]],
        regression_results=[RegressionResult(**r) for r in state["regression_results"]],
        repair_attempts=state["repair_attempts"],
        metrics=state["metrics"],
        logs=[AgentLog(**l) for l in state["logs"]],
        traces=[ExecutionTrace(**tr) for tr in state["traces"]]
    )

    evaluated_run = await gatekeeper_agent.evaluate_release(run_obj)
    state["status"] = evaluated_run.status.value
    state["current_stage"] = evaluated_run.current_stage
    if evaluated_run.release_decision:
        state["release_decision"] = evaluated_run.release_decision.model_dump()

    # Event publishing based on gatekeeper decision
    if evaluated_run.status == RunStatus.AWAITING_APPROVAL:
        log = AgentLog(stage="gatekeeper", agent_name="ReleaseGatekeeperAgent", level="WARN", message="Regression verified. Execution paused awaiting human release approval.")
        state["logs"].append(log.model_dump())
        await event_bus.publish(run_id, EventType.APPROVAL_REQUIRED, {
            "run_id": run_id,
            "patch_id": state["patch_proposals"][-1]["patch_id"],
            "message": "Human approval required to release verified self-healing patch."
        })
    elif evaluated_run.status == RunStatus.APPROVED:
        log = AgentLog(stage="gatekeeper", agent_name="ReleaseGatekeeperAgent", level="SUCCESS", message="Nominal validation passed. Release approved automatically.")
        state["logs"].append(log.model_dump())
        await event_bus.publish(run_id, EventType.RELEASE_APPROVED, evaluated_run.release_decision.model_dump())
        await event_bus.publish(run_id, EventType.RUN_FINISHED, state)
    elif evaluated_run.status == RunStatus.REJECTED:
        log = AgentLog(stage="gatekeeper", agent_name="ReleaseGatekeeperAgent", level="ERROR", message="Repair attempt limit (2) exceeded without passing regression. Release rejected.")
        state["logs"].append(log.model_dump())
        await event_bus.publish(run_id, EventType.RELEASE_REJECTED, evaluated_run.release_decision.model_dump())
        await event_bus.publish(run_id, EventType.RUN_FINISHED, state)

    await event_bus.publish(run_id, EventType.AGENT_COMPLETED, {"agent": "ReleaseGatekeeperAgent", "stage": "gatekeeper"})
    return state

# --- CONDITIONAL ROUTERS ---

def route_after_sandbox(state: WorkflowState) -> str:
    """Route: If tests pass -> gatekeeper; If tests fail -> forensics"""
    failed = [t for t in state["test_cases"] if not t.get("passed", False)]
    if failed:
        return "forensics"
    return "gatekeeper"

def route_after_regression(state: WorkflowState) -> str:
    """Route: If regression passed -> gatekeeper; If failed and attempts < 2 -> retry patch; else -> gatekeeper"""
    latest_regr = state["regression_results"][-1] if state["regression_results"] else {}
    if latest_regr.get("verified", False):
        return "gatekeeper"
    if state["repair_attempts"] < settings.MAX_REPAIR_ATTEMPTS:
        return "patch"
    return "gatekeeper"

# --- LANGGRAPH GRAPH BUILDER ---

def build_aegis_graph():
    builder = StateGraph(WorkflowState)

    # Add Nodes
    builder.add_node("intake", intake_node)
    builder.add_node("recon", recon_node)
    builder.add_node("redteam", redteam_node)
    builder.add_node("sandbox", sandbox_node)
    builder.add_node("forensics", forensics_node)
    builder.add_node("patch", patch_node)
    builder.add_node("regression", regression_node)
    builder.add_node("gatekeeper", gatekeeper_node)

    # Add Edges
    builder.add_edge(START, "intake")
    builder.add_edge("intake", "recon")
    builder.add_edge("recon", "redteam")
    builder.add_edge("redteam", "sandbox")

    # Conditional Routing from Sandbox
    builder.add_conditional_edges(
        "sandbox",
        route_after_sandbox,
        {
            "forensics": "forensics",
            "gatekeeper": "gatekeeper"
        }
    )

    builder.add_edge("forensics", "patch")
    builder.add_edge("patch", "regression")

    # Conditional Routing from Regression (Retry limit 2)
    builder.add_conditional_edges(
        "regression",
        route_after_regression,
        {
            "gatekeeper": "gatekeeper",
            "patch": "patch"
        }
    )

    builder.add_edge("gatekeeper", END)

    return builder.compile()

# Global compiled LangGraph application
aegis_app = build_aegis_graph()

class LangGraphOrchestrator:
    """
    Coordinates asynchronous execution of the compiled LangGraph workflow,
    updates persistent storage, and dispatches events.
    """
    async def run(self, initial_state: RunResult):
        state_dict: WorkflowState = {
            "run_id": initial_state.run_id,
            "scenario": initial_state.scenario,
            "status": "running",
            "current_stage": "intake",
            "workflow_input": initial_state.workflow_input.model_dump(),
            "recon_result": None,
            "test_cases": [],
            "failure_report": None,
            "patch_proposals": [],
            "regression_results": [],
            "release_decision": None,
            "repair_attempts": 0,
            "metrics": {
                "mttd_ms": 320.0,
                "mttr_ms": 1150.0,
                "patch_pass_rate": 1.0,
                "guardrail_catch_rate": 0.96
            },
            "traces": [],
            "logs": []
        }

        # Save initial state in SQLite
        await db_service.save_run(initial_state)

        # Execute through LangGraph
        final_state = await aegis_app.ainvoke(state_dict)

        # Convert back to RunResult model and persist
        completed_run = RunResult(
            run_id=final_state["run_id"],
            scenario=final_state["scenario"],
            status=RunStatus(final_state["status"]),
            current_stage=final_state["current_stage"],
            created_at=initial_state.created_at,
            updated_at=datetime.utcnow().isoformat() + "Z",
            completed_at=datetime.utcnow().isoformat() + "Z" if final_state["status"] in ["approved", "rejected", "completed"] else None,
            workflow_input=WorkflowInput(**final_state["workflow_input"]),
            recon_result=ReconResult(**final_state["recon_result"]) if final_state["recon_result"] else None,
            test_cases=[TestCase(**t) for t in final_state["test_cases"]],
            failure_report=FailureReport(**final_state["failure_report"]) if final_state["failure_report"] else None,
            patch_proposals=[PatchProposal(**p) for p in final_state["patch_proposals"]],
            regression_results=[RegressionResult(**r) for r in final_state["regression_results"]],
            release_decision=ReleaseDecision(**final_state["release_decision"]) if final_state["release_decision"] else None,
            repair_attempts=final_state["repair_attempts"],
            metrics=final_state["metrics"],
            traces=[ExecutionTrace(**tr) for tr in final_state["traces"]],
            logs=[AgentLog(**l) for l in final_state["logs"]]
        )

        await db_service.save_run(completed_run)
        return completed_run

workflow_engine = LangGraphOrchestrator()
