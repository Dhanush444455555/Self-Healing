"""Runnable end-to-end Self-Healing Engine demonstration.

Creates a temporary git-initialized Python app with an intentional bug,
detects the failure via pytest, investigates with Forensics, patches via Aider
(or clearly labeled mock mode if no LLM key is present), validates the patch,
runs regression tests, obtains Gatekeeper decision, and logs to Langfuse.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

from backend.modules.forensics.models import FailureReport
from backend.modules.metrics.repair_metrics import get_repair_metrics
from backend.modules.repair.git_manager import resolve_git_binary
from backend.modules.repair.patch_generator import PatchGenerator
from backend.modules.repair.pipeline import SelfHealingPipeline


def _init_demo_repo(repo_dir: Path) -> None:
    """Create a minimal Python application with an intentional bug and test."""
    (repo_dir / "app").mkdir(parents=True, exist_ok=True)
    (repo_dir / "tests").mkdir(parents=True, exist_ok=True)

    (repo_dir / "app" / "__init__.py").write_text("", encoding="utf-8")
    (repo_dir / "app" / "login.py").write_text(
        '"""Simple authentication helper with an intentional NameError bug."""\n\n\n'
        "def build_welcome_banner(username: str) -> str:\n"
        '    return f"Welcome, {usernme}!"\n',
        encoding="utf-8",
    )
    (repo_dir / "tests" / "test_login.py").write_text(
        "from app.login import build_welcome_banner\n\n\n"
        "def test_build_welcome_banner() -> None:\n"
        '    assert build_welcome_banner("alice") == "Welcome, alice!"\n',
        encoding="utf-8",
    )

    git_bin = resolve_git_binary()
    subprocess.run([git_bin, "init", "-b", "main"], cwd=str(repo_dir), check=True, capture_output=True)
    subprocess.run([git_bin, "config", "user.name", "Demo Bot"], cwd=str(repo_dir), check=True, capture_output=True)
    subprocess.run([git_bin, "config", "user.email", "demo@aegis.local"], cwd=str(repo_dir), check=True, capture_output=True)
    subprocess.run([git_bin, "add", "-A"], cwd=str(repo_dir), check=True, capture_output=True)
    subprocess.run([git_bin, "commit", "-m", "feat: initial buggy login helper"], cwd=str(repo_dir), check=True, capture_output=True)


def run_demo(use_mock: bool | None = None) -> dict:
    """Execute the full self-healing demo and return the structured summary dict."""
    with tempfile.TemporaryDirectory(prefix="aegis_demo_") as tmp_dir:
        repo_dir = Path(tmp_dir) / "sample_app"
        repo_dir.mkdir(parents=True, exist_ok=True)
        _init_demo_repo(repo_dir)

        # Step 1-2: Run pytest to detect the real software failure.
        proc = subprocess.run(
            [sys.executable, "-m", "pytest", "-q"],
            cwd=str(repo_dir),
            capture_output=True,
            text=True,
            check=False,
        )
        initial_output = "\n".join(p for p in (proc.stdout, proc.stderr) if p)

        failure_report = FailureReport(
            run_id="demo_run_001",
            workflow_name="aegis_demo_workflow",
            failed_component="login_service",
            error_message="name 'usernme' is not defined",
            stack_trace=initial_output,
            logs=[
                "component=login_service step=authenticate status=FAILED",
                "NameError: name 'usernme' is not defined in app/login.py:5",
            ],
            workspace_path=str(repo_dir),
            target_files=["app/login.py"],
            test_command="pytest -q",
        )

        pipeline = SelfHealingPipeline(
            max_retries=2,
            patch_generator=PatchGenerator(use_mock=use_mock),
            cleanup_worktrees=True,
        )
        result = pipeline.run(failure_report)
        metrics = get_repair_metrics(pipeline.metrics_tracker)

        output_payload = {
            "initial_test_exit_code": proc.returncode,
            "result": result.model_dump(),
            "metrics": metrics.model_dump(),
            "langfuse_events_count": len(pipeline.trace_logger.events),
            "langfuse_mock_mode": pipeline.trace_logger.mock_mode,
        }
        return output_payload


if __name__ == "__main__":
    summary = run_demo()
    print(json.dumps(summary, indent=2, default=str))
