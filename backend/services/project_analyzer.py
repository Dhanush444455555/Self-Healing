"""
Real Project Analyzer for Aegis-Agent.
Inspects uploaded project source files and runs existing tests inside an isolated
temporary copy to detect actual confirmed errors (syntax errors, runtime/test failures)
without modifying any original project files.
"""
from __future__ import annotations

import ast
import os
import re
import shutil
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

from backend.schemas.models import IssueApprovalStatus, ProjectIssue

_ALLOWED_ENV_KEYS = ("PATH", "SYSTEMROOT", "WINDIR", "COMSPEC", "TEMP", "TMP")


def _restricted_env() -> Dict[str, str]:
    env = {k: os.environ[k] for k in _ALLOWED_ENV_KEYS if k in os.environ}
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["AEGIS_SANDBOX"] = "1"
    return env


def _read_snippet(file_path: Path, line_number: Optional[int], radius: int = 8) -> str:
    if not file_path.is_file():
        return ""
    lines = file_path.read_text(encoding="utf-8", errors="ignore").splitlines()
    if not lines:
        return ""
    if line_number and 1 <= line_number <= len(lines):
        start = max(0, line_number - radius - 1)
        end = min(len(lines), line_number + radius)
        return "\n".join(lines[start:end])
    return "\n".join(lines[:40])


def _find_enclosing_function(source: str, line_number: Optional[int]) -> Optional[str]:
    if not line_number:
        return None
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return None
    best_name: Optional[str] = None
    best_start = -1
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            end_lineno = getattr(node, "end_lineno", node.lineno) or node.lineno
            if node.lineno <= line_number <= end_lineno and node.lineno >= best_start:
                best_start = node.lineno
                best_name = node.name
    return best_name


class ProjectAnalyzer:
    """Detects real errors in an extracted project without modifying source files."""

    def analyze_project(
        self,
        project_id: str,
        run_id: str,
        extracted_dir: Path,
        timeout_seconds: int = 20,
    ) -> List[ProjectIssue]:
        issues: List[ProjectIssue] = []
        if not extracted_dir.exists():
            return issues

        py_files = sorted(
            p for p in extracted_dir.rglob("*.py")
            if "__pycache__" not in p.parts
        )

        # 1. Syntax check across all Python files (confirmed issues)
        syntax_broken_rel: set[str] = set()
        for py_file in py_files:
            rel_path = str(py_file.relative_to(extracted_dir)).replace("\\", "/")
            source = py_file.read_text(encoding="utf-8", errors="ignore")
            try:
                ast.parse(source, filename=rel_path)
            except SyntaxError as exc:
                syntax_broken_rel.add(rel_path)
                ln = exc.lineno or 1
                issues.append(
                    ProjectIssue(
                        issue_id=f"iss_{uuid.uuid4().hex[:8]}",
                        project_id=project_id,
                        run_id=run_id,
                        title=f"SyntaxError in {rel_path}:{ln}",
                        severity="CRITICAL",
                        category="SyntaxError",
                        confirmed=True,
                        file_path=rel_path,
                        function_name=None,
                        line_number=ln,
                        original_code=_read_snippet(py_file, ln),
                        stack_trace=f'File "{rel_path}", line {ln}\nSyntaxError: {exc.msg}',
                        failed_test_output=None,
                        root_cause=f"SyntaxError at {rel_path}:{ln} - {exc.msg}",
                        approval_status=IssueApprovalStatus.AWAITING_APPROVAL,
                    )
                )

        # 2. Run pytest in an isolated temporary copy of the project
        test_files = [
            p for p in py_files
            if p.name.startswith("test_") or p.name.endswith("_test.py") or "tests" in p.parts
        ]
        if test_files:
            issues.extend(self._run_pytest_isolated(project_id, run_id, extracted_dir, timeout_seconds))

        # 3. Static AST inspection for potential issues (kept separate with confirmed=False)
        existing_locations = {(i.file_path, i.line_number) for i in issues}
        for py_file in py_files:
            rel_path = str(py_file.relative_to(extracted_dir)).replace("\\", "/")
            if rel_path in syntax_broken_rel or py_file in test_files:
                continue
            source = py_file.read_text(encoding="utf-8", errors="ignore")
            try:
                tree = ast.parse(source, filename=rel_path)
            except SyntaxError:
                continue
            for node in ast.walk(tree):
                # Detect unsafe eval/exec calls
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in ("eval", "exec"):
                    if (rel_path, node.lineno) not in existing_locations:
                        fn_name = _find_enclosing_function(source, node.lineno)
                        issues.append(
                            ProjectIssue(
                                issue_id=f"iss_{uuid.uuid4().hex[:8]}",
                                project_id=project_id,
                                run_id=run_id,
                                title=f"Unsafe {node.func.id}() call in {rel_path}:{node.lineno}",
                                severity="HIGH",
                                category="SecurityRisk",
                                confirmed=False,
                                file_path=rel_path,
                                function_name=fn_name,
                                line_number=node.lineno,
                                original_code=_read_snippet(py_file, node.lineno),
                                stack_trace=None,
                                failed_test_output=None,
                                root_cause=f"Potential arbitrary code execution via {node.func.id}() at {rel_path}:{node.lineno}",
                                approval_status=IssueApprovalStatus.AWAITING_APPROVAL,
                            )
                        )
                        existing_locations.add((rel_path, node.lineno))

        return issues

    def _run_pytest_isolated(
        self,
        project_id: str,
        run_id: str,
        extracted_dir: Path,
        timeout_seconds: int,
    ) -> List[ProjectIssue]:
        """Copy project to temp dir and execute pytest with stripped env."""
        found: List[ProjectIssue] = []
        with tempfile.TemporaryDirectory(prefix="aegis_proj_test_") as tmpdir:
            work_dir = Path(tmpdir) / "proj"
            shutil.copytree(extracted_dir, work_dir)
            try:
                proc = subprocess.run(
                    [sys.executable, "-m", "pytest", "--tb=short", "-q"],
                    cwd=str(work_dir),
                    env=_restricted_env(),
                    capture_output=True,
                    text=True,
                    timeout=timeout_seconds,
                )
            except subprocess.TimeoutExpired:
                return [
                    ProjectIssue(
                        issue_id=f"iss_{uuid.uuid4().hex[:8]}",
                        project_id=project_id,
                        run_id=run_id,
                        title="Pytest execution timed out",
                        severity="HIGH",
                        category="TimeoutError",
                        confirmed=True,
                        file_path="tests",
                        line_number=None,
                        original_code="",
                        failed_test_output=f"pytest exceeded {timeout_seconds}s timeout",
                        root_cause=f"Test suite timed out after {timeout_seconds}s",
                        approval_status=IssueApprovalStatus.AWAITING_APPROVAL,
                    )
                ]

            combined = (proc.stdout or "") + "\n" + (proc.stderr or "")
            if proc.returncode == 0:
                return found

            # Parse pytest failure sections: "___ test_name ___"
            sections = re.split(r"(?=^_{3,}\s+.+?\s+_{3,}$)", combined, flags=re.MULTILINE)
            failure_blocks = [s for s in sections if s.startswith("___")]
            if not failure_blocks:
                failure_blocks = [combined]

            seen_keys: set[tuple[str, Optional[int], str]] = set()
            for block in failure_blocks:
                # Find traceback file:line references inside project (prefer non-test source files)
                refs = re.findall(r"([A-Za-z0-9_./\\-]+\.py):(\d+):\s*(?:in\s+([A-Za-z0-9_]+))?", block)
                err_match = re.search(r"^E\s+([A-Za-z0-9_.*]+Error|AssertionError|Exception):\s*(.+)$", block, re.MULTILINE)
                err_type = err_match.group(1) if err_match else "TestFailure"
                err_msg = err_match.group(2).strip() if err_match else "Test assertion or runtime failure"

                # Choose the deepest non-test file inside extracted_dir if available
                chosen_file = None
                chosen_line: Optional[int] = None
                chosen_fn: Optional[str] = None
                for raw_f, raw_l, raw_fn in reversed(refs):
                    norm_f = raw_f.replace("\\", "/").lstrip("./")
                    candidate = extracted_dir / norm_f
                    if candidate.is_file():
                        is_test = Path(norm_f).name.startswith("test_") or "/tests/" in f"/{norm_f}"
                        if not is_test or chosen_file is None:
                            chosen_file = norm_f
                            chosen_line = int(raw_l)
                            chosen_fn = raw_fn or None
                            if not is_test:
                                break

                if not chosen_file:
                    # Fallback to first python file in project
                    first_py = next(extracted_dir.rglob("*.py"), None)
                    chosen_file = str(first_py.relative_to(extracted_dir)).replace("\\", "/") if first_py else "unknown.py"

                key = (chosen_file, chosen_line, err_type)
                if key in seen_keys:
                    continue
                seen_keys.add(key)

                full_src_path = extracted_dir / chosen_file
                source_text = full_src_path.read_text(encoding="utf-8", errors="ignore") if full_src_path.is_file() else ""
                if not chosen_fn and source_text and chosen_line:
                    chosen_fn = _find_enclosing_function(source_text, chosen_line)

                severity = "CRITICAL" if err_type in ("SyntaxError", "SecurityError", "ZeroDivisionError", "NameError") else "HIGH"
                found.append(
                    ProjectIssue(
                        issue_id=f"iss_{uuid.uuid4().hex[:8]}",
                        project_id=project_id,
                        run_id=run_id,
                        title=f"{err_type} in {chosen_file}" + (f":{chosen_line}" if chosen_line else ""),
                        severity=severity,
                        category=err_type,
                        confirmed=True,
                        file_path=chosen_file,
                        function_name=chosen_fn,
                        line_number=chosen_line,
                        original_code=_read_snippet(full_src_path, chosen_line),
                        stack_trace=block.strip()[:2000],
                        failed_test_output=combined.strip()[:2500],
                        root_cause=f"{err_type}: {err_msg}",
                        approval_status=IssueApprovalStatus.AWAITING_APPROVAL,
                    )
                )

        return found


project_analyzer = ProjectAnalyzer()
