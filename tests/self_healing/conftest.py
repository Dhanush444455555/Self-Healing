"""Pytest configuration and shared fixtures for Member 3 self-healing tests."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from backend.modules.repair.git_manager import resolve_git_binary  # noqa: E402


@pytest.fixture()
def buggy_git_repo(tmp_path: Path) -> Path:
    """Create a temporary git-initialized Python app with an intentional NameError bug."""
    repo_dir = tmp_path / "buggy_app"
    (repo_dir / "app").mkdir(parents=True)
    (repo_dir / "tests").mkdir(parents=True)

    (repo_dir / "app" / "__init__.py").write_text("", encoding="utf-8")
    (repo_dir / "app" / "login.py").write_text(
        'def authenticate(username: str) -> str:\n'
        '    return f"authenticated:{usernme}"\n',
        encoding="utf-8",
    )
    (repo_dir / "tests" / "test_login.py").write_text(
        "from app.login import authenticate\n\n"
        "def test_authenticate() -> None:\n"
        '    assert authenticate("alice") == "authenticated:alice"\n',
        encoding="utf-8",
    )

    git_bin = resolve_git_binary()
    subprocess.run([git_bin, "init", "-b", "main"], cwd=str(repo_dir), check=True, capture_output=True)
    subprocess.run([git_bin, "config", "user.name", "Test Bot"], cwd=str(repo_dir), check=True, capture_output=True)
    subprocess.run([git_bin, "config", "user.email", "test@aegis.local"], cwd=str(repo_dir), check=True, capture_output=True)
    subprocess.run([git_bin, "add", "-A"], cwd=str(repo_dir), check=True, capture_output=True)
    subprocess.run([git_bin, "commit", "-m", "initial buggy app"], cwd=str(repo_dir), check=True, capture_output=True)
    return repo_dir
