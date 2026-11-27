"""Unit tests for GitManager, PatchGenerator, and RepairEngine."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from backend.modules.forensics.models import ErrorCategory, RootCauseDiagnosis
from backend.modules.repair import (
    GitManager,
    GitSafetyError,
    PatchGenerator,
    RepairEngine,
)


def test_git_manager_isolates_worktree_and_blocks_main_commit(buggy_git_repo: Path) -> None:
    gm = GitManager(buggy_git_repo)
    assert gm.get_current_branch() == "main"

    with pytest.raises(GitSafetyError):
        gm.commit_repair(buggy_git_repo, "illegal direct commit to main")

    with pytest.raises(GitSafetyError):
        gm._run_git(["push", "--force", "origin", "main"])

    isolated = gm.create_isolated_workspace("run_git_001")
    try:
        iso_path = Path(isolated.workspace_path)
        assert iso_path.exists()
        assert isolated.repair_branch.startswith("repair/")
        assert gm.get_current_branch(cwd=iso_path) == isolated.repair_branch

        login_file = iso_path / "app" / "login.py"
        login_file.write_text(
            'def authenticate(username: str) -> str:\n    return f"authenticated:{username}"\n',
            encoding="utf-8",
        )
        changed = gm.get_changed_files(iso_path)
        diff = gm.get_diff(iso_path)
        assert "app/login.py" in changed
        assert "authenticated:{username}" in diff

        reverted = gm.revert_workspace(isolated)
        assert "app/login.py" in reverted
        assert "usernme" in login_file.read_text(encoding="utf-8")
    finally:
        gm.cleanup_worktree(isolated, delete_branch=True)


def test_patch_generator_cli_command_filters_secrets(buggy_git_repo: Path) -> None:
    (buggy_git_repo / ".env").write_text("SECRET_KEY=do_not_touch\n", encoding="utf-8")
    gen = PatchGenerator(model_name="gpt-4o-mini", use_mock=False)
    safe = gen._filter_allowed_targets(
        buggy_git_repo,
        [".env", "backend/core/secret.py", "app/login.py"],
    )
    assert safe == ["app/login.py"]

    cmd = gen.build_cli_command("aider", safe, "Fix bug")
    assert cmd[0] == "aider"
    assert "--yes" in cmd
    assert "--no-auto-commits" in cmd
    assert "app/login.py" in cmd


def test_patch_generator_handles_cli_timeout(
    buggy_git_repo: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def _fake_timeout(*args, **kwargs):
        raise subprocess.TimeoutExpired(cmd="aider", timeout=5)

    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-dummy")
    monkeypatch.setattr("backend.modules.repair.patch_generator.resolve_aider_binary", lambda *a, **kw: "aider")
    monkeypatch.setattr("backend.modules.repair.patch_generator.subprocess.run", _fake_timeout)

    # Ensure SDK import path falls through to CLI path for this test.
    import builtins

    real_import = builtins.__import__

    def _block_aider_import(name, *args, **kwargs):
        if name.startswith("aider"):
            raise ImportError("mocked absent sdk")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", _block_aider_import)

    diagnosis = RootCauseDiagnosis(
        error_type="NameError",
        error_category=ErrorCategory.RUNTIME_ERROR,
        failed_component="login",
        root_cause="Invalid variable reference 'usernme'",
        affected_file="app/login.py",
        affected_files=["app/login.py"],
        confidence=0.9,
        evidence=["NameError: name 'usernme' is not defined"],
    )
    gen = PatchGenerator(timeout_seconds=5, use_mock=False)
    res = gen.generate("run_timeout", buggy_git_repo, diagnosis, target_files=["app/login.py"])
    assert res.patch_generated is False
    assert "timed out" in (res.error or "").lower()


def test_repair_engine_creates_valid_mock_patch_in_isolated_worktree(buggy_git_repo: Path) -> None:
    diagnosis = RootCauseDiagnosis(
        error_type="NameError",
        error_category=ErrorCategory.RUNTIME_ERROR,
        failed_component="login",
        root_cause="Invalid or undefined variable reference 'usernme'",
        affected_file="app/login.py",
        affected_files=["app/login.py"],
        confidence=0.91,
        evidence=["NameError: name 'usernme' is not defined"],
    )
    engine = RepairEngine(patch_generator=PatchGenerator(use_mock=True))
    repair_res, isolated_ws, gm = engine.repair(
        run_id="run_repair_001",
        workspace_path=buggy_git_repo,
        diagnosis=diagnosis,
    )
    try:
        assert repair_res.is_mock is True
        assert repair_res.patch_generated is True
        assert repair_res.patch_valid is True
        assert "app/login.py" in repair_res.changed_files
        # Original repo working copy must remain untouched!
        assert "usernme" in (buggy_git_repo / "app" / "login.py").read_text(encoding="utf-8")
    finally:
        gm.cleanup_worktree(isolated_ws, delete_branch=True)
