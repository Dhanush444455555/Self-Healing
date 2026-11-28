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
from backend.services.smart_remediator import is_comment_only_patch, synthesize_deterministic_fix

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


class ExplainableChatRequest(BaseModel):
    question: str
    project_id: Optional[str] = None
    context: Optional[dict] = None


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

    data = None
    if shared_llm_provider and not getattr(shared_llm_provider, "is_mock_mode", True):
        try:
            response = await shared_llm_provider.generate(prompt)
            json_match = __import__("re").search(r'\{.*\}', response, __import__("re").DOTALL)
            parsed = json.loads(json_match.group() if json_match else response)
            if parsed.get("can_fix") and not is_comment_only_patch(
                parsed.get("original_snippet", ""), parsed.get("patched_snippet", "")
            ):
                data = parsed
        except Exception:
            data = None

    if data is None:
        data = synthesize_deterministic_fix(issue, actual_code)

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
        if latest_sol.get("can_fix") is False or is_comment_only_patch(
            latest_sol.get("original_snippet", ""), latest_sol.get("patched_snippet", "")
        ):
            failed_count += 1
            results.append({
                "issue_id": issue["issue_id"],
                "status": "failed",
                "error": "Comment-only or non-functional patch rejected.",
            })
            continue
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

    # Verify each modified file has a meaningful (non-comment-only) code diff
    meaningful_modified = []
    comment_only_files = []
    diffs_by_file = {}
    import difflib as _dl
    for rel_mod in modified:
        mod_path = working_root / rel_mod
        bak_path = mod_path.with_suffix(mod_path.suffix + ".aegis_backup")
        if mod_path.exists() and bak_path.exists():
            orig_txt = bak_path.read_text(encoding="utf-8", errors="ignore")
            new_txt = mod_path.read_text(encoding="utf-8", errors="ignore")
            if is_comment_only_patch(orig_txt, new_txt):
                comment_only_files.append(rel_mod)
            else:
                meaningful_modified.append(rel_mod)
                diffs_by_file[rel_mod] = "".join(_dl.unified_diff(
                    orig_txt.splitlines(keepends=True),
                    new_txt.splitlines(keepends=True),
                    fromfile=f"a/{rel_mod}",
                    tofile=f"b/{rel_mod}",
                ))

    # Run the project's actual pytest suite in an isolated temp copy of the working copy
    test_passed = True
    test_output = "No test files found"
    test_files_found = [
        p for p in working_root.rglob("*.py")
        if p.name.startswith("test_") or p.name.endswith("_test.py") or "/tests/" in str(p).replace("\\", "/")
    ] if working_root.exists() else []

    if test_files_found:
        import os as _os, shutil as _sh, subprocess as _sp, sys as _sys, tempfile as _tf
        safe_env = {k: _os.environ[k] for k in ("PATH", "SYSTEMROOT", "WINDIR", "COMSPEC", "TEMP", "TMP") if k in _os.environ}
        safe_env["PYTHONDONTWRITEBYTECODE"] = "1"
        with _tf.TemporaryDirectory(prefix="aegis_val_pytest_") as tmpdir:
            wcopy = Path(tmpdir) / "proj"
            _sh.copytree(working_root, wcopy, ignore=_sh.ignore_patterns("__pycache__", ".venv", "venv", "*.aegis_backup"))
            try:
                proc = _sp.run(
                    [_sys.executable, "-m", "pytest", "-p", "no:langsmith", "--tb=short", "-q"],
                    cwd=str(wcopy),
                    env=safe_env,
                    capture_output=True,
                    text=True,
                    timeout=15,
                )
                test_passed = proc.returncode == 0
                test_output = ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()
            except _sp.TimeoutExpired:
                test_passed = False
                test_output = "Pytest execution timed out after 15s."

    # Re-scan working copy to verify errors/vulnerabilities are resolved
    remaining_issues = 0
    if working_root.exists():
        try:
            re_scan = await project_analyzer.analyze(project_id, working)
            remaining_issues = len(re_scan.issues)
        except Exception:
            remaining_issues = max(0, len(issues) - approved)

    total_before = len(issues)
    resolved_issues = max(0, total_before - remaining_issues)
    errors_resolved = (
        len(syntax_errors) == 0
        and test_passed
        and len(comment_only_files) == 0
        and len(meaningful_modified) > 0
    )

    # Never report APPROVED when required tests fail, syntax errors exist, or patches are comment-only
    if not test_passed or syntax_errors or comment_only_files:
        gatekeeper = "REJECTED"
        # Roll back unsuccessful comment-only or failing patches
        for rel_bad in comment_only_files:
            mp = working_root / rel_bad
            bp = mp.with_suffix(mp.suffix + ".aegis_backup")
            if bp.exists():
                mp.write_text(bp.read_text(encoding="utf-8", errors="ignore"), encoding="utf-8")
    elif approved > 0 and len(meaningful_modified) > 0 and remaining_issues == 0:
        gatekeeper = "APPROVED"
    else:
        gatekeeper = "NEEDS_REVIEW"

    repair_report = {
        "detected_issues": [
            {"issue_id": i.get("issue_id"), "title": i.get("title"), "file": i.get("file_path"), "severity": i.get("severity")}
            for i in issues
        ],
        "fixed_issues": [
            {"issue_id": i.get("issue_id"), "title": i.get("title"), "file": i.get("file_path")}
            for i in issues if i.get("approval_status") == "approved" and i.get("file_path") in meaningful_modified
        ],
        "unresolved_issues": [
            {"issue_id": i.get("issue_id"), "title": i.get("title"), "file": i.get("file_path")}
            for i in issues if i.get("approval_status") != "approved" or i.get("file_path") not in meaningful_modified
        ],
        "tested_issues": len(test_files_found),
        "tests_passed": test_passed,
        "test_output": test_output[:2000],
        "comment_only_rejected": comment_only_files,
        "diffs": diffs_by_file,
    }

    validation = {
        "project_id": project_id,
        "syntax_check": "passed" if not syntax_errors else f"failed: {len(syntax_errors)} files",
        "syntax_details": syntax_results,
        "test_check": "passed" if test_passed else "failed",
        "test_output": test_output[:1500],
        "approved_issues": approved,
        "rejected_issues": rejected,
        "total_issues_before": total_before,
        "remaining_issues": remaining_issues,
        "resolved_issues": resolved_issues,
        "errors_resolved": errors_resolved,
        "modified_files": meaningful_modified,
        "gatekeeper_decision": gatekeeper,
        "gatekeeper_reason": (
            f"{len(meaningful_modified)} functional file(s) patched, {resolved_issues} issue(s) resolved, "
            f"tests {'PASSED' if test_passed else 'FAILED'}, {len(syntax_errors)} syntax errors."
        ),
        "repair_report": repair_report,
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

    validation = await get_validation(project_id)
    if validation.get("gatekeeper_decision") != "APPROVED":
        raise HTTPException(
            status_code=400,
            detail=f"Export blocked: validation gatekeeper decision is {validation.get('gatekeeper_decision')} ({validation.get('gatekeeper_reason')})."
        )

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

    verified_fixed = len(validation.get("repair_report", {}).get("fixed_issues", []))
    export_meta = _export_svc.create_repaired_zip(
        project_id=project_id,
        working_copy_path=working,
        original_filename=original_filename,
        modified_files=validation.get("modified_files", modified_files),
        repaired_issues=verified_fixed,
        gatekeeper_decision=validation["gatekeeper_decision"],
        validation_summary=validation.get("repair_report"),
    )

    analysis_store.save_export(export_meta)
    return export_meta


@analysis_router.get("/projects/{project_id}/download")
async def download_repaired_zip(project_id: str):
    """Dynamically validate, package, and stream the repaired ZIP file for download."""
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


@analysis_router.post("/explainable-ai/chat")
async def explainable_ai_chat(req: ExplainableChatRequest):
    """
    Explainable AI assistant endpoint.
    Answers user questions about detected errors, root causes, agent decisions,
    patches, and validation results using live project context + NVIDIA NIM.
    """
    q = (req.question or "").strip()
    if not q:
        raise HTTPException(status_code=400, detail="Question cannot be empty.")

    ctx = req.context or {}
    project_id = req.project_id
    if not project_id:
        try:
            projects = project_service.list_projects()
            if projects:
                project_id = projects[-1].get("project_id")
        except Exception:
            project_id = None

    issues = analysis_store.get_issues(project_id) if project_id else []
    validation = analysis_store.get_validation(project_id) if project_id and hasattr(analysis_store, "get_validation") else None

    summary_lines = []
    if ctx.get("failure"):
        f = ctx["failure"]
        summary_lines.append(f"Active failure: {f.get('type', 'Unknown')} — {f.get('cause', '')} at {f.get('where', '')}")
    if ctx.get("diff"):
        summary_lines.append(f"Active patch diff present ({len(ctx['diff'].splitlines())} lines).")
    if issues:
        summary_lines.append(f"Project {project_id} has {len(issues)} detected issue(s): " + "; ".join(i.get("title", "") for i in issues[:5]))
    if validation:
        summary_lines.append(f"Validation gatekeeper: {validation.get('gatekeeper_decision')} ({validation.get('gatekeeper_reason')})")

    context_blob = "\n".join(summary_lines) or "No active error or project selected yet."

    if shared_llm_provider and not getattr(shared_llm_provider, "is_mock_mode", True):
        try:
            prompt = (
                "You are Aegis Agent, a friendly, thorough, beginner-friendly AI guide for the AEGIS Self-Healing Security Platform.\n"
                "Explain concepts clearly so even someone with zero cybersecurity or coding background can understand.\n"
                "AEGIS Overview: Users upload a project ZIP -> Intake & Recon map files -> Red-Team & Sandbox test for bugs and prompt injection -> "
                "Trace Forensics finds root cause -> Patch Agent creates real code fixes -> Regression Sandbox runs pytest & syntax checks -> "
                "Release Gatekeeper & Human Approval verify before exporting a repaired ZIP. It also includes Prompt Library and Hallucination Detection.\n"
                f"LIVE CONTEXT:\n{context_blob}\n\n"
                f"USER QUESTION: {q}\n\n"
                "Give a clear, structured, in-depth answer."
            )
            answer = await shared_llm_provider.generate(prompt)
            return {"answer": answer.strip(), "mode": "nvidia_nim", "context_used": bool(summary_lines)}
        except Exception:
            pass

    ql = q.lower()
    if any(w in ql for w in ("what is aegis", "what is this", "explain project", "from scratch", "don't know", "dont know", "overview", "about", "how does it work", "how it works")):
        answer = (
            "**Welcome to AEGIS-Agent (Self-Healing AI Security & Code Repair Platform)**\n\n"
            "Think of AEGIS as an **automated security & repair team** for software and AI projects. Even if you're new to coding, here is what it does step by step:\n\n"
            "1. **Upload Your Project (.zip):** You upload any code folder as a ZIP file. AEGIS safely unpacks it in an isolated sandbox (protecting against malicious ZIPs).\n"
            "2. **Scan & Attack (Recon + Red-Team + Sandbox):** Automated agents inspect your files, run your tests, and try safe simulated attacks (like prompt injection or bad inputs) to find hidden bugs.\n"
            "3. **Find the Exact Problem (Trace Forensics):** Instead of just saying 'something failed', AEGIS pinpoints the exact file, line number, and root cause in plain English.\n"
            "4. **Fix the Code (Patch Agent):** AEGIS writes a real source-code fix (never just a comment) and shows you a before-and-after diff.\n"
            "5. **Test the Fix (Regression Sandbox):** It re-runs syntax checks (`ast.parse`) and your project's `pytest` suite in isolation to prove the fix works without breaking anything else.\n"
            "6. **Human Approval & Download:** Nothing is finalized without you. Once you approve the fix and tests pass, AEGIS packages a clean **Repaired ZIP** ready to download."
        )
        if issues:
            answer += f"\n\n**In Your Current Project ({project_id}):** {len(issues)} issue(s) were detected (e.g., `{issues[0].get('title')}`)."
    elif any(w in ql for w in ("agent", "pipeline", "workflow", "steps", "stages")):
        answer = (
            "**How the AEGIS Multi-Agent Team Works:**\n\n"
            "• **Workflow Intake Agent:** Checks your uploaded project or workflow and starts the run.\n"
            "• **Recon Agent:** Maps all source files, tools, prompts, and risky entrypoints.\n"
            "• **Red-Team Agent:** Sends adversarial test cases (prompt injection, schema drift, HTTP 429/500) to expose weaknesses.\n"
            "• **Safe Sandbox:** Runs tests in an isolated temporary environment with stripped secrets.\n"
            "• **Trace Forensics Agent:** Analyzes failures and traces them to the exact file and line.\n"
            "• **Patch Agent:** Synthesizes real code repairs for the root cause.\n"
            "• **Regression & Gatekeeper:** Re-runs tests and blocks release unless all checks pass.\n"
            "• **Human Approval:** Pauses for you to review, ask questions, and approve or reject."
        )
    elif any(w in ql for w in ("zip", "upload", "how to use", "start", "download", "export")):
        answer = (
            "**How to Repair a Project ZIP in AEGIS:**\n\n"
            "1. Open **ZIP Upload** in the left sidebar and drop your `.zip` file.\n"
            "2. Click **Upload ZIP** → then **Start AI Analysis**.\n"
            "3. In **Review & Approve**, click an issue to read the plain-English explanation, click **Generate AI Fix**, and click **Approve Fix**.\n"
            "4. Click **Apply Approved Patches** → AEGIS patches a safe working copy and runs **Validate** (`ast.parse` + `pytest`).\n"
            "5. If `Gatekeeper: APPROVED`, click **Generate Repaired ZIP** → **Download Repaired ZIP**."
        )
    elif any(w in ql for w in ("prompt injection", "hallucination", "prompt library", "security")):
        answer = (
            "**Prompt Injection, Hallucination & Prompt Library in AEGIS:**\n\n"
            "• **Prompt Injection:** When untrusted user text tricks an AI into ignoring its rules or leaking secrets (e.g. *'Ignore previous instructions'*). AEGIS detects missing input guards and adds sanitization boundaries.\n"
            "• **Hallucination Detection:** Tests AI outputs for unsupported claims or fabricated facts using multi-agent verification.\n"
            "• **Prompt Library:** Lets you organize, version, and test system prompts inside folders."
        )
    elif "why" in ql and ("error" in ql or "fail" in ql or "happen" in ql):
        if ctx.get("failure"):
            f = ctx["failure"]
            answer = (
                f"**Root Cause:** {f.get('cause') or f.get('type')}\n\n"
                f"**Where:** `{f.get('where') or 'target module'}`\n"
                f"**Recommended Fix:** {f.get('fix') or 'Apply input validation / defensive logic and re-test in sandbox.'}"
            )
        elif issues:
            top = issues[0]
            answer = (
                f"**Top Detected Issue:** {top.get('title')}\n\n"
                f"**Why it happened:** {top.get('root_cause') or top.get('explanation')}\n"
                f"**Suggested Fix:** {top.get('suggested_fix')}"
            )
        else:
            answer = (
                "No active failure is loaded yet. Upload a project ZIP in **ZIP Upload** or click **Inject fault** "
                "in **Workflow Monitor**—once an error is detected, I will explain its exact root cause and line number."
            )
    elif "patch" in ql or "fix" in ql or "diff" in ql:
        if ctx.get("diff"):
            answer = (
                "**How the Patch Works:**\n"
                "AEGIS synthesizes a minimal, targeted source-code fix (rejecting any comment-only changes) "
                "and verifies it with `ast.parse` + isolated `pytest` execution before Gatekeeper approval.\n\n"
                f"Active diff preview:\n```diff\n{ctx['diff'][:500]}\n```"
            )
        else:
            answer = (
                "No patch diff has been generated yet. Once Forensics identifies the root cause, "
                "the Patch Agent generates a functional code fix and Regression tests verify it."
            )
    elif "gatekeeper" in ql or "validat" in ql or "approv" in ql:
        if validation:
            answer = (
                f"**Gatekeeper Decision:** `{validation.get('gatekeeper_decision')}`\n\n"
                f"**Details:** {validation.get('gatekeeper_reason')}\n"
                "AEGIS only allows `APPROVED` export when syntax checks pass, functional (non-comment) diffs exist, and project tests pass."
            )
        else:
            answer = (
                "**How Validation & Gatekeeper Work:**\n"
                "1. Every approved fix is applied to a safe `working_copy/` (never modifying your original ZIP).\n"
                "2. AEGIS checks Python syntax (`ast.parse`), ensures the diff is non-comment, and runs `pytest` in an isolated temp sandbox.\n"
                "3. Only if all tests pass does Gatekeeper mark the build `APPROVED` for ZIP download."
            )
    else:
        answer = (
            "**I'm Aegis Agent — your guide to this platform!**\n\n"
            "AEGIS automatically scans uploaded projects for code bugs and AI security flaws (like prompt injection), "
            "generates real fixes, validates them with `pytest` in a safe sandbox, and lets you approve before downloading the repaired ZIP.\n\n"
            f"**Current Project Context:** {context_blob}\n\n"
            "Try asking me:\n• *\"What is AEGIS? Explain from scratch\"*\n• *\"How do the agents work?\"*\n• *\"How do I upload and repair a ZIP?\"*\n• *\"Why did this error happen?\"*"
        )

    return {"answer": answer, "mode": "grounded_context", "context_used": bool(summary_lines)}
