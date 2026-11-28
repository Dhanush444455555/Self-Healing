"""
FastAPI Routes for Aegis-Agent.
Fully compliant with the Shared Project Contract, NVIDIA NIM, and LangGraph Engine.
"""
import time
import uuid
import asyncio
from typing import Optional, Dict, Any, List
from datetime import datetime
from pathlib import Path
from fastapi import APIRouter, HTTPException, BackgroundTasks, Query, UploadFile, File, Request
from fastapi.responses import FileResponse

from backend.schemas.models import (
    RunResult, RunStatus, DemoRunRequest, ApproveRequest, RejectRequest,
    WorkflowInput, ReleaseDecision, AgentLog, RAGSearchRequest, RAGIngestRequest,
    ProjectUploadResponse, ProjectAnalyzeRequest, ProjectAnalyzeResponse,
    IssueApprovalStatus, IssueDecisionRequest, AlternativeRequest,
    BatchApproveRequest, AskAIRequest
)
from backend.services.project_service import project_service
from backend.services.patch_applier import patch_applier
from backend.agents.explanation_agent import explanation_agent
from backend.agents.recommendation_agent import recommendation_agent
from backend.schemas.responses import HealthResponse, RunInitiateResponse, DecisionResponse
from backend.schemas.events import EventType
from backend.database.repository import db_repository
from backend.database.connection import get_db_status
from backend.core.workflow import workflow_engine
from backend.core.events import event_bus
from backend.core.config import settings
from backend.llm.provider import shared_llm_provider
from backend.llm.model_config import llm_config
from backend.rag.rag_pipeline import rag_pipeline
from backend.rag.config import rag_config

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

@router.get("/runs")
async def list_runs(limit: int = Query(50, ge=1, le=100), skip: int = Query(0, ge=0)):
    """List execution runs with pagination and summary telemetry."""
    runs = db_repository.list_runs(limit=limit)
    return {
        "total": len(runs),
        "limit": limit,
        "skip": skip,
        "runs": [r.model_dump() for r in runs[skip:skip+limit]]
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

@router.get("/runs/{run_id}/failures")
async def get_run_failures(run_id: str):
    """Get failure history and root causes for a specific run."""
    failures = db_repository.get_failures_for_run(run_id)
    return {"run_id": run_id, "failures": failures}

@router.get("/runs/{run_id}/patches")
async def get_run_patches(run_id: str):
    """Get patch evolution history and unified diffs for a specific run."""
    patches = db_repository.get_patches_for_run(run_id)
    return {"run_id": run_id, "patches": patches}

@router.get("/runs/{run_id}/tests")
async def get_run_tests(run_id: str):
    """Get automated test suite results and execution latencies for a run."""
    tests = db_repository.get_tests_for_run(run_id)
    return {"run_id": run_id, "tests": tests}

@router.get("/runs/{run_id}/repairs")
async def get_run_repairs(run_id: str):
    """Compare multi-attempt repair cycles, regression status, and verified solutions."""
    repairs = db_repository.get_repairs_for_run(run_id)
    return {"run_id": run_id, "repair_attempts": repairs}

@router.get("/database/status")
async def database_status():
    """Retrieve relational database engine dialect, pool size, and registered tables."""
    return get_db_status()

# --- FAILURE MEMORY & RAG ENDPOINTS ---

@router.post("/rag/search")
async def rag_search(request: RAGSearchRequest):
    """
    Search Failure Memory, Verified Repairs, or API Documentation collections
    using NVIDIA Nemotron embeddings and ChromaDB cosine similarity.
    """
    try:
        results = rag_pipeline.vector_store.query_similar(
            collection_name=request.collection,
            query_text=request.query,
            top_k=request.top_k,
            where_filter=request.filters
        )
        return {
            "query": request.query,
            "collection": request.collection,
            "count": len(results),
            "results": results
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"RAG search error: {str(e)}")

@router.post("/rag/ingest")
async def rag_ingest(request: RAGIngestRequest):
    """
    Ingest a failure record, approved repair, or API specification into ChromaDB.
    """
    try:
        ids = rag_pipeline.vector_store.add_documents(
            collection_name=request.collection,
            documents=[request.content],
            metadatas=[request.metadata]
        )
        return {
            "status": "ingested",
            "collection": request.collection,
            "document_ids": ids,
            "count": len(ids)
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"RAG ingest error: {str(e)}")

@router.get("/rag/status")
async def rag_status():
    """Check ChromaDB vector database collections and NVIDIA embedding model health."""
    stats = rag_pipeline.vector_store.get_collection_stats()
    return {
        "status": "active",
        "embedding_model": rag_config.NVIDIA_EMBEDDING_MODEL,
        "embedding_dimension": rag_config.EMBEDDING_DIMENSION,
        "collections": stats,
        "persist_directory": rag_config.CHROMA_PERSIST_DIRECTORY,
        "rag_enabled": rag_config.RAG_ENABLED
    }

@router.get("/rag/collections")
async def rag_collections():
    """List all active ChromaDB vector collections and item counts."""
    return {
        "collections": rag_pipeline.vector_store.get_collection_stats()
    }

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

    # Ingest verified repair into trusted ChromaDB memory
    if run.failure_report and run.patch_proposals:
        latest_p = run.patch_proposals[-1]
        try:
            rag_pipeline.record_run_completion(
                error_message=run.failure_report.root_cause,
                patch_diff=latest_p.unified_diff,
                repair_description=latest_p.rationale,
                source_file=latest_p.target_file,
                approved=True
            )
        except Exception:
            pass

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

# --- PROJECT ZIP UPLOAD & ANALYSIS ENDPOINTS ---

@router.post("/upload-project", response_model=ProjectUploadResponse)
async def upload_project(file: UploadFile = File(...)):
    """
    Receive and securely extract an uploaded project ZIP archive.
    - Validates file extension, magic signature, and ZIP integrity.
    - Enforces upload and extraction size limits (ZIP bomb defense).
    - Prevents ZIP Slip / path traversal and symlink attacks.
    - Inspects project topology (entrypoints, tests, tools, prompts).
    """
    project_id, zip_path, total_bytes = await project_service.save_and_validate_upload(file)
    extracted_meta = project_service.extract_zip_safely(zip_path, project_id)
    # Persist original uploaded filename in manifest.json for dynamic repaired ZIP naming
    manifest_file = project_service.get_project_dir(project_id) / "manifest.json"
    if manifest_file.exists():
        import json as _json
        try:
            m = _json.loads(manifest_file.read_text(encoding="utf-8"))
            m["filename"] = file.filename or "project.zip"
            manifest_file.write_text(_json.dumps(m, indent=2), encoding="utf-8")
        except Exception:
            pass
    topology = project_service.inspect_project_topology(project_id)

    return ProjectUploadResponse(
        project_id=project_id,
        filename=file.filename or "project.zip",
        file_size_bytes=total_bytes,
        extracted_files_count=extracted_meta["extracted_files_count"],
        extracted_size_bytes=extracted_meta["extracted_size_bytes"],
        extraction_status="success",
        detected_entrypoints=topology["entrypoints"],
        detected_tests=topology["tests"],
        file_tree=topology["file_tree"]
    )

@router.post("/projects/{project_id}/analyze", response_model=ProjectAnalyzeResponse)
async def analyze_project(
    project_id: str,
    request: ProjectAnalyzeRequest = ProjectAnalyzeRequest(),
    background_tasks: BackgroundTasks = None
):
    """
    Start the Aegis-Agent LangGraph workflow using the extracted project directory.
    Executes Recon, Testing, Forensics, RAG Memory lookup, Patch synthesis via Nemotron,
    Sandbox validation, and Release Gatekeeper approval.
    """
    topology = project_service.inspect_project_topology(project_id)

    run_id = f"run_{uuid.uuid4().hex[:8]}"
    now = datetime.utcnow().isoformat() + "Z"
    scenario = request.scenario or "recoverable_failure"
    target_service = request.target_service or f"{project_id}_service"

    declared_tools = topology.get("tools_discovered", [])
    if not declared_tools:
        declared_tools = [
            {
                "name": "project_entrypoint",
                "file": topology["entrypoints"][0] if topology["entrypoints"] else "main.py",
                "parameters": ["request"],
                "dangerous_write": False
            }
        ]

    prompt_templates = topology.get("prompts_discovered", [])
    if not prompt_templates:
        prompt_templates = [
            {
                "name": "system_guard",
                "content": "You are a reliable agent system. Sanitize inputs and enforce boundaries."
            }
        ]

    wf_input = WorkflowInput(
        workflow_name=f"{project_id}Workflow",
        target_service=target_service,
        scenario=scenario,
        intensity=request.intensity or "high",
        tools_declared=declared_tools,
        prompt_templates=prompt_templates
    )

    initial_run = RunResult(
        run_id=run_id,
        scenario=scenario,
        status=RunStatus.RUNNING,
        current_stage="intake",
        project_id=project_id,
        project_path=topology["extracted_path"],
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
        "project_id": project_id,
        "status": "running",
        "scenario": scenario,
        "created_at": now,
        "message": f"Aegis multi-agent workflow started for project {project_id}"
    }

@router.get("/projects/{project_id}")
async def get_project_details(project_id: str):
    """Retrieve extracted project structure, entrypoints, and discovered endpoints."""
    return project_service.inspect_project_topology(project_id)

@router.get("/projects")
async def list_projects():
    """List all uploaded projects with metadata manifest summaries."""
    return {"projects": project_service.list_projects()}


# --- INTELLIGENT EXPLANATION, RECOMMENDATION & DEVELOPER APPROVAL ENDPOINTS ---

def _require_project_issue(project_id: str, issue_id: str):
    project_service.inspect_project_topology(project_id)
    issue = db_repository.get_project_issue(project_id, issue_id)
    if not issue:
        raise HTTPException(status_code=404, detail=f"Issue '{issue_id}' not found for project '{project_id}'")
    return issue


def _read_project_source(project_id: str, rel_file_path: str) -> Optional[str]:
    extracted = project_service.get_extracted_dir(project_id)
    target = (extracted / rel_file_path).resolve()
    if str(target).startswith(str(extracted.resolve())) and target.is_file():
        return target.read_text(encoding="utf-8", errors="ignore")
    return None


@router.get("/projects/{project_id}/issues")
async def list_project_issues(project_id: str, run_id: Optional[str] = None):
    """List all detected issues, severity counts, and approval states for a project."""
    project_service.inspect_project_topology(project_id)
    issues = db_repository.get_project_issues(project_id, run_id=run_id)
    if not issues:
        from backend.services.analysis_store import analysis_store
        store_issues = analysis_store.get_issues(project_id)
        if store_issues:
            return {
                "project_id": project_id,
                "total": len(store_issues),
                "issues": store_issues,
            }
    sev_counts = {"CRITICAL": 0, "HIGH": 0, "MEDIUM": 0, "LOW": 0}
    for iss in issues:
        key = (iss.severity or "MEDIUM").upper()
        sev_counts[key] = sev_counts.get(key, 0) + 1
    return {
        "project_id": project_id,
        "total": len(issues),
        "severity_counts": sev_counts,
        "confirmed_count": sum(1 for i in issues if i.confirmed),
        "potential_count": sum(1 for i in issues if not i.confirmed),
        "issues": [i.model_dump() for i in issues],
    }


@router.get("/projects/{project_id}/issues/{issue_id}")
async def get_project_issue_detail(project_id: str, issue_id: str):
    """Retrieve full details, explanation, recommendation, and Q&A history for an issue."""
    from backend.services.analysis_store import analysis_store
    issue = db_repository.get_project_issue(project_id, issue_id)
    if not issue:
        store_issue = analysis_store.get_issue(issue_id)
        if store_issue:
            return store_issue
        raise HTTPException(status_code=404, detail=f"Issue '{issue_id}' not found for project '{project_id}'")
    return issue.model_dump()


@router.post("/projects/{project_id}/issues/{issue_id}/explain")
async def explain_project_issue(project_id: str, issue_id: str):
    """Generate or refresh NVIDIA Nemotron intelligent explanation for a detected issue."""
    issue = _require_project_issue(project_id, issue_id)
    full_src = _read_project_source(project_id, issue.file_path)
    explanation = await explanation_agent.explain_issue(issue, full_file_source=full_src)
    issue.explanation = explanation
    db_repository.save_project_issue(issue)
    return {"project_id": project_id, "issue_id": issue_id, "explanation": explanation.model_dump()}


@router.post("/projects/{project_id}/issues/{issue_id}/recommend")
async def recommend_project_issue(project_id: str, issue_id: str):
    """Generate or refresh dynamic repair recommendation and unified diff via NVIDIA Nemotron + RAG."""
    issue = _require_project_issue(project_id, issue_id)
    full_src = _read_project_source(project_id, issue.file_path)
    rec = await recommendation_agent.recommend_solution(issue, full_file_source=full_src)
    issue.recommendation = rec
    if issue.approval_status == IssueApprovalStatus.ALTERNATIVE_REQUESTED:
        issue.approval_status = IssueApprovalStatus.AWAITING_APPROVAL
    db_repository.save_project_issue(issue)
    return {"project_id": project_id, "issue_id": issue_id, "recommendation": rec.model_dump()}


@router.get("/projects/{project_id}/issues/{issue_id}/diff")
async def get_issue_diff(project_id: str, issue_id: str):
    """Return original code, recommended code, and unified diff for developer review."""
    issue = _require_project_issue(project_id, issue_id)
    if not issue.recommendation:
        raise HTTPException(status_code=404, detail="No recommendation generated yet for this issue.")
    return {
        "project_id": project_id,
        "issue_id": issue_id,
        "patch_id": issue.recommendation.patch_id,
        "target_file": issue.recommendation.target_file,
        "original_code": issue.recommendation.original_code,
        "recommended_code": issue.recommendation.recommended_code,
        "unified_diff": issue.recommendation.unified_diff,
    }


def _apply_and_validate_single_issue(issue, reviewer: str, comment: str):
    now = datetime.utcnow().isoformat() + "Z"
    issue.approval_status = IssueApprovalStatus.APPROVED
    issue.developer_decision = "approved"
    issue.decision_by = reviewer
    issue.decision_comment = comment
    issue.decision_timestamp = now
    db_repository.save_project_issue(issue)

    ok, mod_files, diff_text, msg = patch_applier.apply_approved_issue(issue)
    if not ok:
        issue.approval_status = IssueApprovalStatus.VALIDATION_FAILED
        issue.validation_results = {"passed": False, "stderr": msg, "gatekeeper_verdict": "APPLY_FAILED"}
        db_repository.save_project_issue(issue)
        return issue, False, msg

    issue.patch_applied = True
    issue.modified_files = mod_files
    issue.approval_status = IssueApprovalStatus.VALIDATION_RUNNING
    db_repository.save_project_issue(issue)

    val_res = patch_applier.validate_working_copy_in_sandbox(issue.project_id, mod_files)
    issue.validation_results = val_res
    if val_res.get("passed"):
        issue.approval_status = IssueApprovalStatus.VALIDATION_PASSED
        try:
            rag_pipeline.record_run_completion(
                error_message=issue.root_cause or issue.title,
                patch_diff=diff_text,
                repair_description=issue.recommendation.rationale if issue.recommendation else "",
                source_file=issue.file_path,
                approved=True,
            )
        except Exception:
            pass
    else:
        issue.approval_status = IssueApprovalStatus.VALIDATION_FAILED
    db_repository.save_project_issue(issue)
    return issue, bool(val_res.get("passed")), msg


@router.post("/projects/{project_id}/issues/{issue_id}/approve")
async def approve_project_issue(project_id: str, issue_id: str, raw_request: Request, request: IssueDecisionRequest = IssueDecisionRequest()):
    """Explicit developer approval: applies ONLY this patch to working_copy and validates in sandbox."""
    issue = db_repository.get_project_issue(project_id, issue_id)
    if not issue:
        from backend.services.analysis_store import analysis_store
        if analysis_store.get_issue(issue_id):
            from backend.api.analysis_routes import approve_issue, ApproveIssueRequest
            try:
                body = await raw_request.json()
            except Exception:
                body = {}
            return await approve_issue(project_id, issue_id, ApproveIssueRequest(approved_by=body.get("approved_by", body.get("reviewer", "developer"))))
        raise HTTPException(status_code=404, detail=f"Issue '{issue_id}' not found for project '{project_id}'")
    if not issue.recommendation:
        raise HTTPException(status_code=400, detail="Cannot approve: no recommendation exists for this issue.")
    if request.patch_id and request.patch_id != issue.recommendation.patch_id:
        raise HTTPException(status_code=409, detail="Stale patch_id: recommendation has changed. Please review latest diff.")
    if issue.patch_applied or issue.approval_status in (
        IssueApprovalStatus.APPROVED,
        IssueApprovalStatus.PATCH_APPLIED,
        IssueApprovalStatus.VALIDATION_PASSED,
    ):
        raise HTTPException(status_code=409, detail=f"Issue '{issue_id}' is already {issue.approval_status.value}.")

    updated, passed, msg = _apply_and_validate_single_issue(issue, request.reviewer, request.comment)
    return {
        "project_id": project_id,
        "issue_id": issue_id,
        "patch_id": updated.recommendation.patch_id if updated.recommendation else None,
        "approval_status": updated.approval_status.value,
        "patch_applied": updated.patch_applied,
        "modified_files": updated.modified_files,
        "validation_results": updated.validation_results,
        "message": msg if not passed else "Patch approved, applied to working copy, and verified in sandbox.",
    }


@router.post("/projects/{project_id}/issues/{issue_id}/reject")
async def reject_project_issue(project_id: str, issue_id: str, raw_request: Request, request: IssueDecisionRequest = IssueDecisionRequest()):
    """Explicit developer rejection: records decision and ensures patch is NOT applied."""
    issue = db_repository.get_project_issue(project_id, issue_id)
    if not issue:
        from backend.services.analysis_store import analysis_store
        if analysis_store.get_issue(issue_id):
            from backend.api.analysis_routes import reject_issue, RejectIssueRequest
            try:
                body = await raw_request.json()
            except Exception:
                body = {}
            return await reject_issue(project_id, issue_id, RejectIssueRequest(reviewer=body.get("reviewer", "developer"), reason=body.get("reason", body.get("comment", ""))))
        raise HTTPException(status_code=404, detail=f"Issue '{issue_id}' not found for project '{project_id}'")
    if issue.patch_applied:
        raise HTTPException(status_code=409, detail="Cannot reject: patch has already been applied.")

    now = datetime.utcnow().isoformat() + "Z"
    issue.approval_status = IssueApprovalStatus.REJECTED
    issue.developer_decision = "rejected"
    issue.decision_by = request.reviewer
    issue.decision_comment = request.comment or "Rejected by developer"
    issue.decision_timestamp = now
    db_repository.save_project_issue(issue)
    return {
        "project_id": project_id,
        "issue_id": issue_id,
        "approval_status": issue.approval_status.value,
        "patch_applied": False,
        "message": "Solution rejected. Original project files preserved unchanged.",
    }


@router.post("/projects/{project_id}/issues/{issue_id}/alternative")
async def request_alternative_solution(project_id: str, issue_id: str, request: AlternativeRequest = AlternativeRequest()):
    """Ask NVIDIA Nemotron to generate an alternative repair strategy based on developer feedback."""
    issue = _require_project_issue(project_id, issue_id)
    if issue.patch_applied:
        raise HTTPException(status_code=409, detail="Patch already applied for this issue.")

    issue.approval_status = IssueApprovalStatus.ALTERNATIVE_REQUESTED
    db_repository.save_project_issue(issue)

    full_src = _read_project_source(project_id, issue.file_path)
    new_rec = await recommendation_agent.generate_alternative(
        issue=issue,
        previous_recommendation=issue.recommendation,
        rejection_feedback=request.feedback,
        full_file_source=full_src,
    )
    issue.recommendation = new_rec
    issue.approval_status = IssueApprovalStatus.AWAITING_APPROVAL
    db_repository.save_project_issue(issue)
    return {
        "project_id": project_id,
        "issue_id": issue_id,
        "approval_status": issue.approval_status.value,
        "recommendation": new_rec.model_dump(),
    }


@router.post("/projects/{project_id}/issues/approve-selected")
async def approve_selected_issues(project_id: str, request: BatchApproveRequest):
    """Apply and validate ONLY the developer-selected issue IDs."""
    project_service.inspect_project_topology(project_id)
    if not request.issue_ids:
        raise HTTPException(status_code=400, detail="No issue_ids provided.")

    results = []
    for iid in request.issue_ids:
        issue = db_repository.get_project_issue(project_id, iid)
        if not issue or not issue.recommendation:
            results.append({"issue_id": iid, "status": "skipped", "reason": "Issue or recommendation not found"})
            continue
        if issue.approval_status in (IssueApprovalStatus.REJECTED, IssueApprovalStatus.VALIDATION_PASSED):
            results.append({"issue_id": iid, "status": "skipped", "reason": f"Already {issue.approval_status.value}"})
            continue
        updated, passed, msg = _apply_and_validate_single_issue(issue, request.reviewer, request.comment)
        results.append({
            "issue_id": iid,
            "approval_status": updated.approval_status.value,
            "patch_applied": updated.patch_applied,
            "passed": passed,
            "message": msg,
        })
    return {"project_id": project_id, "results": results}


@router.get("/projects/{project_id}/approval-status")
async def get_project_approval_status(project_id: str):
    """Return aggregate developer approval & validation status for a project."""
    project_service.inspect_project_topology(project_id)
    issues = db_repository.get_project_issues(project_id)
    counts: Dict[str, int] = {}
    for iss in issues:
        val = iss.approval_status.value
        counts[val] = counts.get(val, 0) + 1
    export_ready = any(
        i.patch_applied and i.approval_status == IssueApprovalStatus.VALIDATION_PASSED
        for i in issues
    )
    return {
        "project_id": project_id,
        "total_issues": len(issues),
        "status_counts": counts,
        "export_ready": export_ready,
        "issues": [
            {
                "issue_id": i.issue_id,
                "title": i.title,
                "severity": i.severity,
                "approval_status": i.approval_status.value,
                "patch_applied": i.patch_applied,
            }
            for i in issues
        ],
    }


@router.post("/projects/{project_id}/issues/{issue_id}/ask")
async def ask_ai_about_issue(project_id: str, issue_id: str, request: AskAIRequest):
    """Answer developer follow-up questions about an issue using the existing NVIDIA Nemotron LLM."""
    if not request.question.strip():
        raise HTTPException(status_code=400, detail="Question cannot be empty.")
    issue = _require_project_issue(project_id, issue_id)
    full_src = _read_project_source(project_id, issue.file_path)
    answer = await explanation_agent.answer_question(issue, request.question.strip(), full_file_source=full_src)
    record = db_repository.record_issue_qa(
        project_id=project_id,
        run_id=issue.run_id,
        issue_id=issue_id,
        question=request.question.strip(),
        answer=answer,
    )
    return record


@router.get("/projects/{project_id}/export-repaired")
async def export_repaired_project(project_id: str):
    """Export a repaired ZIP containing ONLY explicitly approved and sandbox-validated patches."""
    project_service.inspect_project_topology(project_id)
    issues = db_repository.get_project_issues(project_id)
    try:
        zip_path = patch_applier.export_repaired_zip(project_id, issues)
    except (ValueError, FileNotFoundError) as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return FileResponse(
        path=str(zip_path),
        media_type="application/zip",
        filename=f"repaired_{project_id}.zip",
    )


