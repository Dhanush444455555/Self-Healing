"""Repair Engine coordinating workspace isolation, Aider patch generation, and validation."""

from __future__ import annotations

import time
from pathlib import Path

from backend.modules.forensics.models import (
    PatchValidationResult,
    RepairResult,
    RootCauseDiagnosis,
)
from backend.modules.repair.git_manager import GitManager, IsolatedWorkspace
from backend.modules.repair.patch_generator import PatchGenerator
from backend.modules.repair.patch_validator import PatchValidator


class RepairEngine:
    """Coordinates isolated Git repair workspaces, Aider patch generation, and validation."""

    def __init__(
        self,
        patch_generator: PatchGenerator | None = None,
        patch_validator: PatchValidator | None = None,
        max_retries: int = 2,
    ) -> None:
        self.patch_generator = patch_generator or PatchGenerator()
        self.patch_validator = patch_validator or PatchValidator()
        self.max_retries = max(1, max_retries)

    def repair(
        self,
        run_id: str,
        workspace_path: str | Path,
        diagnosis: RootCauseDiagnosis,
        target_files: list[str] | None = None,
        external_sandbox_path: str | Path | None = None,
        retry_attempt: int = 1,
    ) -> tuple[RepairResult, IsolatedWorkspace, GitManager]:
        """Generate and validate a repair patch inside an isolated Git workspace."""
        started = time.perf_counter()
        git_manager = GitManager(workspace_path)
        isolated = git_manager.create_isolated_workspace(
            run_id=f"{run_id}-try-{retry_attempt}",
            external_sandbox_path=external_sandbox_path,
        )
        isolated_gm = GitManager(isolated.workspace_path, git_binary=git_manager.git_bin)

        allowed_targets = target_files or diagnosis.affected_files or (
            [diagnosis.affected_file] if diagnosis.affected_file else []
        )
        patch_result = self.patch_generator.generate(
            run_id=run_id,
            workspace_path=isolated.workspace_path,
            diagnosis=diagnosis,
            target_files=allowed_targets,
            git_manager=isolated_gm,
        )

        if patch_result.patch_generated:
            validation_result = self.patch_validator.validate(
                workspace_path=isolated.workspace_path,
                changed_files=patch_result.changed_files,
                diff_text=patch_result.diff_text,
                allowed_files=allowed_targets or None,
            )
        else:
            validation_result = PatchValidationResult(
                valid=False,
                is_empty=True,
                reasons=[patch_result.error or "No patch was generated."],
            )

        repair_result = RepairResult(
            run_id=run_id,
            workspace_path=str(Path(workspace_path).resolve()),
            isolated_workspace_path=isolated.workspace_path,
            repair_branch=isolated.repair_branch,
            original_branch=isolated.original_branch,
            original_commit=isolated.original_commit,
            patch_generated=patch_result.patch_generated,
            patch_valid=validation_result.valid,
            changed_files=patch_result.changed_files,
            diff_text=patch_result.diff_text,
            patch_result=patch_result,
            validation_result=validation_result,
            retry_count=retry_attempt,
            duration_seconds=round(time.perf_counter() - started, 4),
            is_mock=patch_result.is_mock,
        )
        return repair_result, isolated, isolated_gm


def generate_patch(
    run_id: str,
    workspace_path: str | Path,
    diagnosis: RootCauseDiagnosis,
    target_files: list[str] | None = None,
    use_mock: bool | None = None,
) -> RepairResult:
    """Public Member-1 integration entrypoint for generating and validating a patch."""
    generator = PatchGenerator(use_mock=use_mock) if use_mock is not None else PatchGenerator()
    engine = RepairEngine(patch_generator=generator)
    result, _, _ = engine.repair(
        run_id=run_id,
        workspace_path=workspace_path,
        diagnosis=diagnosis,
        target_files=target_files,
    )
    return result
