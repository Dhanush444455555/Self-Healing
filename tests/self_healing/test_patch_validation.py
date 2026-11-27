"""Unit tests for PatchValidator security, syntax, and boundary rules."""

from __future__ import annotations

from pathlib import Path

from backend.modules.repair.patch_validator import PatchValidator, validate_patch


def _make_diff(path: str) -> str:
    return f"diff --git a/{path} b/{path}\n--- a/{path}\n+++ b/{path}\n@@ -1 +1 @@\n-old\n+new\n"


def test_validator_accepts_valid_python_patch(tmp_path: Path) -> None:
    target = tmp_path / "app" / "calc.py"
    target.parent.mkdir(parents=True)
    target.write_text("def add(a: int, b: int) -> int:\n    return a + b\n", encoding="utf-8")

    result = validate_patch(
        workspace_path=tmp_path,
        changed_files=["app/calc.py"],
        diff_text=_make_diff("app/calc.py"),
        allowed_files=["app/calc.py"],
    )
    assert result.valid is True
    assert result.reasons == []
    assert result.checked_files == ["app/calc.py"]


def test_validator_rejects_empty_and_malformed_patches(tmp_path: Path) -> None:
    empty_res = validate_patch(workspace_path=tmp_path, changed_files=[], diff_text="")
    assert empty_res.valid is False
    assert empty_res.is_empty is True

    malformed_res = validate_patch(
        workspace_path=tmp_path,
        changed_files=["app/calc.py"],
        diff_text="not a unified diff",
    )
    assert malformed_res.valid is False
    assert any("malformed" in r.lower() for r in malformed_res.reasons)


def test_validator_rejects_syntax_errors(tmp_path: Path) -> None:
    bad_py = tmp_path / "app" / "broken.py"
    bad_py.parent.mkdir(parents=True)
    bad_py.write_text("def broken(:\n    pass\n", encoding="utf-8")

    result = validate_patch(
        workspace_path=tmp_path,
        changed_files=["app/broken.py"],
        diff_text=_make_diff("app/broken.py"),
    )
    assert result.valid is False
    assert "app/broken.py" in result.syntax_errors


def test_validator_blocks_env_secrets_protected_folders_and_traversal(tmp_path: Path) -> None:
    validator = PatchValidator()

    for forbidden in (
        ".env",
        ".env.production",
        "config/secrets.json",
        "keys/id_rsa",
        "backend/core/orchestrator.py",
        "backend/modules/evaluation/scorer.py",
        "../outside.py",
    ):
        res = validator.validate(
            workspace_path=tmp_path,
            changed_files=[forbidden],
            diff_text=_make_diff(forbidden),
        )
        assert res.valid is False, f"Expected {forbidden} to be rejected"
        expected_checked = forbidden[2:] if forbidden.startswith("./") else forbidden
        assert expected_checked in res.blocked_files
