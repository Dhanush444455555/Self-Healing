"""
Aegis-Agent Analysis & Repair API Routes.
Adds to existing routes.py without modifying it.
Complete workflow: analyze → issues → solutions → approve/reject → patch → export/download
"""
import asyncio
import json
import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from backend.core.config import settings
from backend.llm.provider import shared_llm_provider
from backend.services.analysis_store import analysis_store
from backend.services.analyzer import project_analyzer, ProjectAnalyzer
from backend.services.patch_manager import patch_manager, PatchApplicationError
from backend.services.export_service import make_export_service
from backend.services.project_service import project_service

analysis_router = APIRouter(prefix="/api", tags=["analysis"])

# Wire LLM into analyzer
project_analyzer.llm_provider = shared_llm_provider

# Export service
_export_svc = make_export_service(settings.PROJECTS_DIR)

# ── In-progress analysis tracking ────────────────────────────────────────────
_analysis_progress: dict = {}   # project_id → {"status", "message", "percent"}


# ── Request/Response models ───────────────────────────────────────────────────

class ApproveIssueRequest(BaseModel):
    approved_by: str = "developer"

class RejectIssueRequest(BaseModel):
    reviewer: str = "developer"
    reason: str = ""

class GenerateSolutionRequest(BaseModel):
    attempt_number: int = 1

class ApplyPatchRequest(BaseModel):
    solution_id: str
    working_copy_path: Optional[str] = None


# ── Helper: get extracted path ────────────────────────────────────────────────

def _extracted_path(project_id: str) -> str:
    proj_dir = project_service.get_project_dir(project_id)
    extracted = proj_dir / "extracted"
    if not extracted.exists():
        raise HTTPException(status_code=404, detail=f"Extracted source not found for project {project_id}")
    return str(extracted)


# ── Analysis endpoints ────────────────────────────────────────────────────────

@analysis_router.post("/projects/{project_id}/analyze-full")
async def start_full_analysis(project_id: str, background_tasks: BackgroundTasks):
    """
    Start intelligent project analysis across all swarm agents.
    Runs in background — poll /analysis for real-time status.
    """
    _analysis_progress[project_id] = {"status": "running", "message": "Workflow Intake: Ingesting repository…", "percent": 5}

    def _update_prog(pct: int, msg: str):
        _analysis_progress[project_id] = {"status": "running", "message": msg, "percent": pct}

    async def _run():
        try:
            _update_prog(10, "Workflow Intake: Validating repository structure…")
            extracted = _extracted_path(project_id)
            result = await project_analyzer.analyze(project_id, extracted, progress_callback=_update_prog)
            _update_prog(95, "Gatekeeper: Packaging solutions and patch proposals…")
            analysis_store.save_analysis(project_id, result)
            _analysis_progress[project_id] = {
                "status": "completed",
                "message": f"Analysis complete — {len(result.issues)} issues found.",
                "percent": 100,
                "total_issues": len(result.issues),
                "language": result.topology.language,
            }
        except Exception as e:
            _analysis_progress[project_id] = {"status": "error", "message": str(e), "percent": 0}

    asyncio.create_task(_run())
    return {"project_id": project_id, "status": "running", "message": "Analysis started in background"}


@analysis_router.get("/projects/{project_id}/analysis")
async def get_analysis_status(project_id: str):
    """Get current analysis status and summary."""
    progress = _analysis_progress.get(project_id)
    db_analysis = analysis_store.get_latest_analysis(project_id)
    return {
        "project_id": project_id,
        "progress": progress or {"status": "not_started"},
        "analysis": db_analysis,
    }


@analysis_router.get("/projects/{project_id}/issues")
async def list_issues(project_id: str):
    """List all detected issues for a project."""
    issues = analysis_store.get_issues(project_id)
    return {
        "project_id": project_id,
        "total": len(issues),
        "issues": issues,
    }


@analysis_router.get("/projects/{project_id}/issues/{issue_id}")
async def get_issue(project_id: str, issue_id: str):
    """Get full details for a specific issue."""
    issue = analysis_store.get_issue(issue_id)
    if not issue:
        raise HTTPException(status_code=404, detail=f"Issue {issue_id} not found")
    solutions = analysis_store.get_solutions(issue_id)
    return {**issue, "solutions": solutions}


# ── Solution generation ───────────────────────────────────────────────────────

@analysis_router.post("/projects/{project_id}/issues/{issue_id}/solutions")
async def generate_solution(project_id: str, issue_id: str, req: GenerateSolutionRequest = GenerateSolutionRequest()):
    """Generate an AI-powered solution for a specific issue using NVIDIA Nemotron."""
    issue = analysis_store.get_issue(issue_id)
    if not issue:
        raise HTTPException(status_code=404, detail=f"Issue {issue_id} not found")

    # Read the actual file for context
    extracted = _extracted_path(project_id)
    file_path = Path(extracted)
    actual_code = ""
    target_file = issue.get("file_path", "")
    if target_file:
        matches = list(file_path.rglob(Path(target_file).name))
        if matches:
            try:
                actual_code = matches[0].read_text(encoding="utf-8", errors="ignore")[:3000]
            except Exception:
                pass

    prompt = f"""You are an expert software engineer generating a repair for a detected code issue.

ISSUE DETAILS:
Title: {issue['title']}
Category: {issue['category']}
Severity: {issue['severity']}
File: {issue['file_path']}
Line: {issue.get('line_number', 'unknown')}
Code snippet: {issue.get('code_snippet', 'not available')}
Explanation: {issue['explanation']}
Root cause: {issue['root_cause']}
Suggested fix direction: {issue['suggested_fix']}

ACTUAL FILE CONTENT (context):
{actual_code or '(file not available)'}

TASK: Generate a precise, minimal repair for this specific issue.
- Only change what is necessary to fix the issue.
- Preserve the surrounding code structure.
- Do NOT refactor unrelated code.
- If you cannot reliably fix it, say so clearly.

Respond in JSON:
{{
  "can_fix": true/false,
  "cannot_fix_reason": "reason if can_fix is false",
  "target_file": "{issue.get('file_path', '')}",
  "original_snippet": "exact code to replace (must exist in the file)",
  "patched_snippet": "replacement code",
  "unified_diff": "--- a/file\\n+++ b/file\\n@@ ... @@\\n context lines",
  "rationale": "why this fix resolves the root cause",
  "confidence_score": 0.0-1.0,
  "side_effects": "potential side effects of this change",
  "validation_steps": ["step1", "step2"]
}}"""

    try:
        response = await shared_llm_provider.generate(prompt)
        json_match = __import__("re").search(r'\{.*\}', response, __import__("re").DOTALL)
        if json_match:
            data = json.loads(json_match.group())
        else:
            data = json.loads(response)
    except Exception as e:
        # Fallback: return structured response from issue's suggested_fix
        data = {
            "can_fix": True,
            "target_file": issue.get("file_path", ""),
            "original_snippet": issue.get("code_snippet", ""),
            "patched_snippet": f"# Fix: {issue['suggested_fix']}\n{issue.get('code_snippet', '')}",
            "unified_diff": "",
            "rationale": f"[LLM unavailable] {issue['suggested_fix']}",
            "confidence_score": 0.3,
            "side_effects": "Manual review required — LLM-generated solution unavailable.",
            "validation_steps": [issue.get("validation_method", "Run test suite")],
            "llm_error": str(e),
        }

    solution = {
        "attempt_number": req.attempt_number,
        "target_file": data.get("target_file", issue.get("file_path")),
        "original_snippet": data.get("original_snippet", ""),
        "patched_snippet": data.get("patched_snippet", ""),
        "unified_diff": data.get("unified_diff", ""),
        "rationale": data.get("rationale", ""),
        "confidence_score": data.get("confidence_score", 0.5),
        "llm_reasoning": data.get("side_effects", "") + "\n" + str(data.get("validation_steps", [])),
        "can_fix": data.get("can_fix", True),
        "cannot_fix_reason": data.get("cannot_fix_reason"),
    }

    solution_id = analysis_store.save_solution(project_id, issue_id, solution)
    return {"solution_id": solution_id, **solution}


@analysis_router.get("/projects/{project_id}/issues/{issue_id}/diff")
async def get_issue_diff(project_id: str, issue_id: str):
    """Get code diff for the latest solution of an issue."""
    solutions = analysis_store.get_solutions(issue_id)
    if not solutions:
        return {"diff": "", "message": "No solutions generated yet"}
    latest = solutions[-1]
    diff_lines = []
    if latest.get("original_snippet") and latest.get("patched_snippet"):
        import difflib
        diff_lines = list(difflib.unified_diff(
            latest["original_snippet"].splitlines(keepends=True),
            latest["patched_snippet"].splitlines(keepends=True),
            fromfile="original",
            tofile="patched",
        ))
    return {
        "issue_id": issue_id,
        "solution_id": latest["solution_id"],
        "diff": "".join(diff_lines),
        "original": latest.get("original_snippet"),
        "patched": latest.get("patched_snippet"),
    }


# ── Developer approval endpoints ──────────────────────────────────────────────

@analysis_router.post("/projects/{project_id}/issues/{issue_id}/approve")
async def approve_issue(project_id: str, issue_id: str, req: ApproveIssueRequest = ApproveIssueRequest()):
    """Developer approves the proposed solution for an issue."""
    if not analysis_store.approve_issue(issue_id, req.approved_by):
        raise HTTPException(status_code=404, detail=f"Issue {issue_id} not found")
    return {
        "issue_id": issue_id,
        "status": "approved",
        "approved_by": req.approved_by,
        "approved_at": datetime.utcnow().isoformat() + "Z",
        "message": "Solution approved. Use /apply-patches to apply approved repairs.",
    }


@analysis_router.post("/projects/{project_id}/issues/{issue_id}/reject")
async def reject_issue(project_id: str, issue_id: str, req: RejectIssueRequest = RejectIssueRequest()):
    """Developer rejects the proposed solution for an issue."""
    if not analysis_store.reject_issue(issue_id, req.reason, req.reviewer):
        raise HTTPException(status_code=404, detail=f"Issue {issue_id} not found")
    return {
        "issue_id": issue_id,
        "status": "rejected",
        "reviewer": req.reviewer,
        "reason": req.reason,
        "rejected_at": datetime.utcnow().isoformat() + "Z",
        "message": "Solution rejected. Use /solutions to generate an alternative.",
    }


@analysis_router.post("/projects/{project_id}/issues/{issue_id}/alternative")
async def request_alternative(project_id: str, issue_id: str):
    """Request an alternative solution (increments attempt number)."""
    existing = analysis_store.get_solutions(issue_id)
    attempt = len(existing) + 1
    return await generate_solution(project_id, issue_id, GenerateSolutionRequest(attempt_number=attempt))


# ── Patch application ─────────────────────────────────────────────────────────

@analysis_router.post("/projects/{project_id}/apply-patches")
async def apply_approved_patches(project_id: str):
    """
    Apply all approved solutions to a working copy.
    ONLY applies issues with approval_status='approved'.
    Original extracted source is NEVER modified.
    """
    issues = analysis_store.get_issues(project_id)
    approved = [i for i in issues if i.get("approval_status") == "approved"]
    if not approved:
        return {"message": "No approved issues to apply", "applied": 0}

    extracted = _extracted_path(project_id)
    working_copy = patch_manager.get_working_copy_path(project_id, extracted)

    applied_count = 0
    failed_count = 0
    results = []

    for issue in approved:
        solutions = analysis_store.get_solutions(issue["issue_id"])
        if not solutions:
            results.append({"issue_id": issue["issue_id"], "status": "skipped", "reason": "no solution generated"})
            continue

        latest_sol = solutions[-1]
        try:
            apply_result = patch_manager.apply_snippet_patch(
                working_copy,
                latest_sol.get("target_file", issue["file_path"]),
                latest_sol.get("original_snippet", ""),
                latest_sol.get("patched_snippet", ""),
                latest_sol.get("unified_diff", ""),
            )
            analysis_store.save_patch_application(project_id, issue["issue_id"], latest_sol["solution_id"], {
                **apply_result,
                "working_copy_path": working_copy,
            })
            applied_count += 1
            results.append({"issue_id": issue["issue_id"], "status": "applied", "file": apply_result["modified_file"]})
        except PatchApplicationError as e:
            failed_count += 1
            results.append({"issue_id": issue["issue_id"], "status": "failed", "error": str(e)})

    modified_files = patch_manager.list_modified_files(working_copy)
    return {
        "project_id": project_id,
        "working_copy_path": working_copy,
        "applied": applied_count,
        "failed": failed_count,
        "modified_files": modified_files,
        "results": results,
    }


# ── Validation ────────────────────────────────────────────────────────────────

@analysis_router.get("/projects/{project_id}/validation")
async def get_validation(project_id: str):
    """Get validation results for a project's patches."""
    # Basic syntax validation on working copy
    working = patch_manager.get_working_copy_path(project_id, _extracted_path(project_id))
    working_root = Path(working)
    syntax_results = {}

    if working_root.exists():
        for py_file in working_root.rglob("*.py"):
            rel = str(py_file.relative_to(working_root)).replace("\\", "/")
            if any(skip in rel for skip in ["__pycache__", ".venv", "venv"]):
                continue
            try:
                content = py_file.read_text(encoding="utf-8", errors="ignore")
                __import__("ast").parse(content)
                syntax_results[rel] = "ok"
            except SyntaxError as e:
                syntax_results[rel] = f"SyntaxError: {e.msg} at line {e.lineno}"

    issues = analysis_store.get_issues(project_id)
    approved = sum(1 for i in issues if i.get("approval_status") == "approved")
    rejected = sum(1 for i in issues if i.get("approval_status") == "rejected")
    modified = patch_manager.list_modified_files(working) if working_root.exists() else []

    syntax_errors = {k: v for k, v in syntax_results.items() if v != "ok"}
    gatekeeper = "APPROVED" if approved > 0 and len(syntax_errors) == 0 else (
        "REJECTED" if syntax_errors else "NEEDS_REVIEW"
    )

    validation = {
        "project_id": project_id,
        "syntax_check": "passed" if not syntax_errors else f"failed: {len(syntax_errors)} files",
        "syntax_details": syntax_results,
        "approved_issues": approved,
        "rejected_issues": rejected,
        "modified_files": modified,
        "gatekeeper_decision": gatekeeper,
        "gatekeeper_reason": f"{approved} approved repairs, {len(syntax_errors)} syntax errors, {len(modified)} files modified",
    }

    analysis_store.save_validation(project_id, validation)
    return validation


# ── Export & Download ─────────────────────────────────────────────────────────

@analysis_router.post("/projects/{project_id}/export")
async def export_repaired_zip(project_id: str):
    """
    Package the working copy (approved patches applied) into a downloadable ZIP.
    Original ZIP is NEVER modified.
    Only available after at least one approved patch has been applied.
    """
    extracted = _extracted_path(project_id)
    working = patch_manager.get_working_copy_path(project_id, extracted)
    if not Path(working).exists():
        raise HTTPException(status_code=400, detail="No working copy found. Apply patches first.")

    modified_files = patch_manager.list_modified_files(working)
    issues = analysis_store.get_issues(project_id)
    approved_count = sum(1 for i in issues if i.get("approval_status") == "approved")

    if approved_count == 0:
        raise HTTPException(status_code=400, detail="No approved patches found. Developer must approve at least one solution.")

    # Get original filename from project manifest
    proj_dir = project_service.get_project_dir(project_id)
    manifest_path = proj_dir / "manifest.json"
    original_filename = "project.zip"
    if manifest_path.exists():
        try:
            manifest = json.loads(manifest_path.read_text())
            original_filename = manifest.get("filename", "project.zip")
        except Exception:
            pass

    export_meta = _export_svc.create_repaired_zip(
        project_id=project_id,
        working_copy_path=working,
        original_filename=original_filename,
        modified_files=modified_files,
        repaired_issues=approved_count,
        gatekeeper_decision="APPROVED",
    )

    analysis_store.save_export(export_meta)
    return export_meta


@analysis_router.get("/projects/{project_id}/download")
async def download_repaired_zip(project_id: str):
    """Dynamically package (if needed) and stream the full repaired ZIP file for download."""
    export_meta = analysis_store.get_export(project_id)
    if not export_meta or not Path(export_meta.get("export_path", "")).exists():
        export_meta = await export_repaired_zip(project_id)

    export_path = Path(export_meta["export_path"])
    if not export_path.exists():
        raise HTTPException(status_code=404, detail="Export file not found on disk.")

    return FileResponse(
        path=str(export_path),
        filename=export_meta["repaired_filename"],
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{export_meta["repaired_filename"]}"'},
    )


@analysis_router.get("/projects/{project_id}/export-status")
async def get_export_status(project_id: str):
    """Check if a repaired ZIP has been generated."""
    export_meta = analysis_store.get_export(project_id)
    if not export_meta:
        return {"ready": False, "project_id": project_id}
    return {"ready": True, **export_meta}
