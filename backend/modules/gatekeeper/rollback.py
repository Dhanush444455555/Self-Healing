"""Rollback manager that safely reverts rejected repairs in isolated workspaces."""

from __future__ import annotations

from backend.modules.forensics.models import RollbackRecord
from backend.modules.repair.git_manager import GitManager, IsolatedWorkspace


class RollbackManager:
    """Reverts rejected patches in the isolated workspace without touching main/user work."""

    def __init__(self) -> None:
        self._history: list[RollbackRecord] = []

    @property
    def history(self) -> list[RollbackRecord]:
        return list(self._history)

    def revert(
        self,
        run_id: str,
        workspace: IsolatedWorkspace,
        git_manager: GitManager,
        reason: str,
        cleanup_worktree: bool = False,
    ) -> RollbackRecord:
        """Revert changes in the isolated workspace and record an audit entry."""
        try:
            reverted_files = git_manager.revert_workspace(workspace)
            if cleanup_worktree:
                git_manager.cleanup_worktree(workspace, delete_branch=False)
            record = RollbackRecord(
                run_id=run_id,
                workspace_path=workspace.workspace_path,
                repair_branch=workspace.repair_branch,
                reason=reason,
                reverted_files=reverted_files,
                success=True,
            )
        except Exception as exc:
            record = RollbackRecord(
                run_id=run_id,
                workspace_path=workspace.workspace_path,
                repair_branch=workspace.repair_branch,
                reason=reason,
                reverted_files=[],
                success=False,
                error=str(exc),
            )
        self._history.append(record)
        return record
