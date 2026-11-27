"""Git isolation and patch tracking manager for safe repair attempts."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

_PROTECTED_BRANCHES = {"main", "master"}
_SAFE_BRANCH_RE = re.compile(r"[^a-zA-Z0-9/_-]+")


class GitSafetyError(RuntimeError):
    """Raised when an unsafe Git operation (such as committing to main) is attempted."""


@dataclass(frozen=True)
class IsolatedWorkspace:
    """Represents an isolated Git repair workspace (worktree or branch)."""

    run_id: str
    repo_root: str
    workspace_path: str
    repair_branch: str
    original_branch: str
    original_commit: str
    is_worktree: bool = False


def resolve_git_binary(explicit_binary: str | None = None) -> str:
    """Resolve the git executable across PATH, GIT_BIN, and Windows MinGit locations."""
    candidates: list[str] = []
    if explicit_binary:
        candidates.append(explicit_binary)
    if env_bin := os.getenv("GIT_BIN"):
        candidates.append(env_bin)
    if which_git := shutil.which("git"):
        candidates.append(which_git)

    local_app_data = os.getenv("LOCALAPPDATA")
    if local_app_data:
        winget_pkg_root = Path(local_app_data) / "Microsoft" / "WinGet" / "Packages"
        if winget_pkg_root.is_dir():
            for match in winget_pkg_root.glob("Git.MinGit*/cmd/git.exe"):
                candidates.append(str(match))
        for std_path in (
            Path("C:/Program Files/Git/cmd/git.exe"),
            Path("C:/Program Files (x86)/Git/cmd/git.exe"),
        ):
            if std_path.is_file():
                candidates.append(str(std_path))

    for candidate in candidates:
        if Path(candidate).is_file() or shutil.which(candidate):
            return candidate
    raise FileNotFoundError("Git executable not found. Set GIT_BIN or add git to PATH.")


class GitManager:
    """Manages isolated Git worktrees/branches, diffs, and safe reversions."""

    def __init__(self, repo_path: str | Path, git_binary: str | None = None) -> None:
        self.repo_path = Path(repo_path).resolve()
        self.git_bin = resolve_git_binary(git_binary)

    def _run_git(
        self,
        args: list[str],
        cwd: Path | None = None,
        timeout: int = 30,
        check: bool = True,
    ) -> subprocess.CompletedProcess[str]:
        if any(flag in args for flag in ("--force", "-f", "--force-with-lease")) and "push" in args:
            raise GitSafetyError("Force-push is strictly prohibited by GitManager.")

        proc = subprocess.run(
            [self.git_bin, *args],
            cwd=str(cwd or self.repo_path),
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        if check and proc.returncode != 0:
            raise RuntimeError(
                f"git {' '.join(args)} failed (code {proc.returncode}): {proc.stderr.strip()}"
            )
        return proc

    def get_current_branch(self, cwd: Path | None = None) -> str:
        proc = self._run_git(["rev-parse", "--abbrev-ref", "HEAD"], cwd=cwd)
        return proc.stdout.strip()

    def get_head_commit(self, cwd: Path | None = None) -> str:
        proc = self._run_git(["rev-parse", "HEAD"], cwd=cwd)
        return proc.stdout.strip()

    def create_isolated_workspace(
        self,
        run_id: str,
        worktree_base: str | Path | None = None,
        external_sandbox_path: str | Path | None = None,
    ) -> IsolatedWorkspace:
        """Create an isolated repair worktree (preferred) or repair branch."""
        original_branch = self.get_current_branch()
        original_commit = self.get_head_commit()

        sanitized = _SAFE_BRANCH_RE.sub("-", run_id).strip("-") or "attempt"
        repair_branch = f"repair/{sanitized}"

        if external_sandbox_path:
            sandbox_dir = Path(external_sandbox_path).resolve()
            return IsolatedWorkspace(
                run_id=run_id,
                repo_root=str(self.repo_path),
                workspace_path=str(sandbox_dir),
                repair_branch=repair_branch,
                original_branch=original_branch,
                original_commit=original_commit,
                is_worktree=False,
            )

        base_dir = (
            Path(worktree_base).resolve()
            if worktree_base
            else self.repo_path.parent / ".aegis_worktrees"
        )
        base_dir.mkdir(parents=True, exist_ok=True)
        worktree_dir = base_dir / f"wt-{sanitized}"

        if worktree_dir.exists():
            self._run_git(["worktree", "remove", "--force", str(worktree_dir)], check=False)
            shutil.rmtree(worktree_dir, ignore_errors=True)

        # Delete stale local repair branch if re-running same run_id.
        self._run_git(["branch", "-D", repair_branch], check=False)
        self._run_git(
            ["worktree", "add", "-b", repair_branch, str(worktree_dir), original_commit]
        )

        return IsolatedWorkspace(
            run_id=run_id,
            repo_root=str(self.repo_path),
            workspace_path=str(worktree_dir),
            repair_branch=repair_branch,
            original_branch=original_branch,
            original_commit=original_commit,
            is_worktree=True,
        )

    def get_changed_files(self, workspace_path: str | Path) -> list[str]:
        """List modified, added, or untracked files inside the repair workspace."""
        ws = Path(workspace_path).resolve()
        proc = self._run_git(["status", "--porcelain"], cwd=ws)
        changed: list[str] = []
        for raw_line in proc.stdout.splitlines():
            if not raw_line.strip():
                continue
            path_part = raw_line[3:].strip()
            if " -> " in path_part:
                path_part = path_part.split(" -> ", 1)[1].strip()
            changed.append(path_part.replace("\\", "/"))
        return changed

    def get_diff(self, workspace_path: str | Path) -> str:
        """Capture the unified diff (staged + unstaged + untracked preview) in workspace."""
        ws = Path(workspace_path).resolve()
        tracked_diff = self._run_git(["diff", "HEAD"], cwd=ws, check=False).stdout

        # Include new untracked files in diff output so validator sees non-empty changes.
        status_proc = self._run_git(["status", "--porcelain"], cwd=ws, check=False)
        untracked_diffs: list[str] = []
        for line in status_proc.stdout.splitlines():
            if line.startswith("?? "):
                rel = line[3:].strip()
                target = ws / rel
                if target.is_file():
                    try:
                        content = target.read_text(encoding="utf-8")
                    except OSError:
                        content = "<binary or unreadable>"
                    untracked_diffs.append(
                        f"diff --git a/{rel} b/{rel}\nnew file mode 100644\n"
                        f"--- /dev/null\n+++ b/{rel}\n@@ -0,0 +1,1 @@\n+{content}\n"
                    )
        return (tracked_diff + "\n".join(untracked_diffs)).strip()

    def commit_repair(self, workspace_path: str | Path, message: str) -> str:
        """Commit changes only inside a non-main repair branch."""
        ws = Path(workspace_path).resolve()
        branch = self.get_current_branch(cwd=ws)
        if branch in _PROTECTED_BRANCHES:
            raise GitSafetyError(
                f"Refusing to commit directly to protected branch '{branch}'."
            )
        self._run_git(["add", "-A"], cwd=ws)
        self._run_git(["commit", "-m", message], cwd=ws)
        return self.get_head_commit(cwd=ws)

    def revert_workspace(self, workspace: IsolatedWorkspace) -> list[str]:
        """Revert all uncommitted changes in the isolated repair workspace."""
        ws = Path(workspace.workspace_path)
        if not ws.exists():
            return []
        changed = self.get_changed_files(ws)
        self._run_git(["reset", "--hard", workspace.original_commit], cwd=ws, check=False)
        self._run_git(["clean", "-fd"], cwd=ws, check=False)
        return changed

    def cleanup_worktree(self, workspace: IsolatedWorkspace, delete_branch: bool = False) -> None:
        """Remove an isolated worktree without affecting the main repository working tree."""
        root_cwd = Path(workspace.repo_root)
        if workspace.is_worktree:
            self._run_git(
                ["worktree", "remove", "--force", workspace.workspace_path],
                cwd=root_cwd,
                check=False,
            )
            shutil.rmtree(workspace.workspace_path, ignore_errors=True)
        if delete_branch and workspace.repair_branch not in _PROTECTED_BRANCHES:
            self._run_git(["branch", "-D", workspace.repair_branch], cwd=root_cwd, check=False)
