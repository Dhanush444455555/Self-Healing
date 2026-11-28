"""
Safe Patch Application & Post-Approval Sandbox Validation Service.
Enforces strict Human-in-the-Loop rules:
- Never applies a patch unless issue.approval_status == IssueApprovalStatus.APPROVED.
- Never modifies the original uploaded ZIP or `extracted/` directory.
- Applies approved patches only to a separate `working_copy/` inside the project directory.
- Runs real syntax and pytest validation in an isolated temp sandbox.
- Exports a repaired ZIP only for approved and validated changes.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Tuple

from backend.agents.recommendation_agent import compute_unified_diff
from backend.schemas.models import IssueApprovalStatus, ProjectIssue
from backend.services.project_service import project_service
from backend.services.smart_remediator import is_comment_only_patch

_ALLOWED_ENV_KEYS = ("PATH", "SYSTEMROOT", "WINDIR", "COMSPEC", "TEMP", "TMP")


def _restricted_env() -> Dict[str, str]:
    env = {k: os.environ[k] for k in _ALLOWED_ENV_KEYS if k in os.environ}
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["AEGIS_SANDBOX"] = "1"
    return env


class PatchApplierService:
    """Applies explicitly approved patches to a separate working copy and validates in sandbox."""

    def get_working_copy_dir(self, project_id: str) -> Path:
        return project_service.get_project_dir(project_id) / "working_copy"

    def ensure_working_copy(self, project_id: str) -> Path:
        extracted = project_service.get_extracted_dir(project_id)
        working = self.get_working_copy_dir(project_id)
        if not extracted.exists():
            raise FileNotFoundError(f"Extracted project not found for {project_id}")
        if not working.exists():
            shutil.copytree(extracted, working)
        return working

    def apply_approved_issue(self, issue: ProjectIssue) -> Tuple[bool, List[str], str, str]:
        """
        Apply an explicitly approved issue's recommended_code to `working_copy/`.
        Returns: (success, modified_files, diff_text, message)
        """
        if issue.approval_status != IssueApprovalStatus.APPROVED:
            return False, [], "", f"Refused: issue {issue.issue_id} is not approved (status={issue.approval_status})."
        if not issue.recommendation:
            return False, [], "", f"Refused: issue {issue.issue_id} has no recommendation."

        working_dir = self.ensure_working_copy(issue.project_id).resolve()
        target_rel = issue.recommendation.target_file.replace("\\", "/").lstrip("/")
        target_path = (working_dir / target_rel).resolve()

        # Enforce project workspace boundary
        try:
            common = os.path.commonpath([str(working_dir), str(target_path)])
        except ValueError:
            return False, [], "", "Security violation: target path escapes project workspace."
        if common != str(working_dir):
            return False, [], "", "Security violation: target path escapes project workspace."
        if not target_path.is_file():
            return False, [], "", f"Target file '{target_rel}' not found in working copy."

        original_full = target_path.read_text(encoding="utf-8", errors="ignore")
        rec_code = issue.recommendation.recommended_code

        if not rec_code.strip():
            return False, [], "", "Recommended code is empty; nothing to apply."

        # If recommended_code is a snippet inside original_full, replace snippet; otherwise replace file content
        if issue.recommendation.original_code and issue.recommendation.original_code in original_full and len(rec_code) < len(original_full):
            updated_full = original_full.replace(issue.recommendation.original_code, rec_code, 1)
        else:
            updated_full = rec_code

        if is_comment_only_patch(original_full, updated_full):
            return False, [], "", "Refused: comment-only or no-op patch cannot be applied as a repair."

        # Write only to working_copy (original extracted/ and archive.zip remain untouched)
        target_path.write_text(updated_full, encoding="utf-8")
        diff_text = compute_unified_diff(target_rel, original_full, updated_full)
        return True, [target_rel], diff_text, f"Applied approved patch {issue.recommendation.patch_id} to working copy."

    def validate_working_copy_in_sandbox(
        self,
        project_id: str,
        target_files: List[str],
        timeout_seconds: int = 25,
    ) -> Dict[str, Any]:
        """
        Run real syntax validation (py_compile) and pytest inside an isolated temp copy
        of `working_copy/` with stripped environment variables.
        """
        working_dir = self.ensure_working_copy(project_id)
        with tempfile.TemporaryDirectory(prefix="aegis_val_sandbox_") as tmpdir:
            sandbox_proj = Path(tmpdir) / "proj"
            shutil.copytree(working_dir, sandbox_proj)

            # 1. Syntax check all Python files
            syntax_errors: List[str] = []
            py_files = [p for p in sandbox_proj.rglob("*.py") if "__pycache__" not in p.parts]
            for py_f in py_files:
                res = subprocess.run(
                    [sys.executable, "-m", "py_compile", str(py_f)],
                    cwd=str(sandbox_proj),
                    env=_restricted_env(),
                    capture_output=True,
                    text=True,
                    timeout=10,
                )
                if res.returncode != 0:
                    syntax_errors.append(res.stderr.strip() or f"Syntax error in {py_f.name}")

            if syntax_errors:
                return {
                    "passed": False,
                    "syntax_valid": False,
                    "syntax_errors": syntax_errors,
                    "tests_ran": False,
                    "pytest_exit_code": None,
                    "stdout": "",
                    "stderr": "\n".join(syntax_errors),
                    "gatekeeper_verdict": "FAILED_SYNTAX",
                }

            # 2. Run pytest if test files exist
            test_files = [
                p for p in py_files
                if p.name.startswith("test_") or p.name.endswith("_test.py") or "tests" in p.parts
            ]
            if not test_files:
                return {
                    "passed": True,
                    "syntax_valid": True,
                    "syntax_errors": [],
                    "tests_ran": False,
                    "pytest_exit_code": 0,
                    "stdout": "Syntax validation passed. No pytest files in project.",
                    "stderr": "",
                    "gatekeeper_verdict": "PASSED_SYNTAX_ONLY",
                }

            try:
                proc = subprocess.run(
                    [sys.executable, "-m", "pytest", "-p", "no:langsmith", "-v", "--tb=short"],
                    cwd=str(sandbox_proj),
                    env=_restricted_env(),
                    capture_output=True,
                    text=True,
                    timeout=timeout_seconds,
                )
                passed = proc.returncode == 0
                return {
                    "passed": passed,
                    "syntax_valid": True,
                    "syntax_errors": [],
                    "tests_ran": True,
                    "pytest_exit_code": proc.returncode,
                    "stdout": proc.stdout.strip()[:4000],
                    "stderr": proc.stderr.strip()[:2000],
                    "gatekeeper_verdict": "APPROVED_FOR_EXPORT" if passed else "BLOCKED_TEST_FAILURE",
                }
            except subprocess.TimeoutExpired:
                return {
                    "passed": False,
                    "syntax_valid": True,
                    "syntax_errors": [],
                    "tests_ran": True,
                    "pytest_exit_code": -1,
                    "stdout": "",
                    "stderr": f"Sandbox pytest timed out after {timeout_seconds}s",
                    "gatekeeper_verdict": "BLOCKED_TIMEOUT",
                }

    def export_repaired_zip(self, project_id: str, issues: List[ProjectIssue]) -> Path:
        """
        Generate a repaired ZIP ONLY if at least one issue was approved, applied, and passed validation.
        Original archive.zip and extracted/ remain untouched.
        """
        approved_and_validated = [
            i for i in issues
            if i.patch_applied and i.approval_status == IssueApprovalStatus.VALIDATION_PASSED
        ]
        if not approved_and_validated:
            raise ValueError("No approved and validated repairs exist for export.")

        working_dir = self.get_working_copy_dir(project_id)
        if not working_dir.exists():
            raise FileNotFoundError("Working copy does not exist.")

        export_path = project_service.get_project_dir(project_id) / f"repaired_{project_id}.zip"
        with zipfile.ZipFile(export_path, "w", zipfile.ZIP_DEFLATED) as zf:
            for file_path in working_dir.rglob("*"):
                if file_path.is_file() and "__pycache__" not in file_path.parts:
                    arcname = str(file_path.relative_to(working_dir)).replace("\\", "/")
                    zf.write(file_path, arcname)
        return export_path


patch_applier = PatchApplierService()
