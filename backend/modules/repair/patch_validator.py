"""Patch validator enforcing syntax, non-emptiness, and strict file safety policies."""

from __future__ import annotations

import ast
import json
from pathlib import Path, PurePosixPath

from backend.modules.forensics.models import PatchValidationResult

DEFAULT_PROTECTED_PREFIXES: tuple[str, ...] = (
    "backend/core/",
    "backend/agents/",
    "backend/api/",
    "backend/schemas/",
    "backend/modules/redteam/",
    "backend/modules/sandbox/",
    "backend/modules/evaluation/",
    "frontend/",
)

DEFAULT_FORBIDDEN_PATTERNS: tuple[str, ...] = (
    ".env",
    ".env.*",
    "*.pem",
    "*.key",
    "*.p12",
    "*secret*",
    "*credential*",
    "*id_rsa*",
    ".git/*",
)


def _strip_dot_slash(rel_path: str) -> str:
    norm = rel_path.replace("\\", "/")
    while norm.startswith("./"):
        norm = norm[2:]
    return norm


def _is_forbidden_file(rel_path: str) -> bool:
    posix = PurePosixPath(_strip_dot_slash(rel_path))
    name = posix.name.lower()
    full = posix.as_posix().lower()
    if name == ".env" or name.startswith(".env."):
        return True
    for pattern in DEFAULT_FORBIDDEN_PATTERNS:
        if posix.match(pattern) or PurePosixPath(name).match(pattern):
            return True
    if any(tok in full for tok in ("secrets/", "credentials/", ".ssh/")):
        return True
    return False


def _is_protected_team_path(rel_path: str) -> bool:
    norm = _strip_dot_slash(rel_path)
    return any(norm.startswith(prefix) for prefix in DEFAULT_PROTECTED_PREFIXES)


def _has_valid_diff_structure(diff_text: str) -> bool:
    stripped = diff_text.strip()
    if not stripped:
        return False
    return ("diff --git" in stripped) or ("--- " in stripped and "+++ " in stripped)


class PatchValidator:
    """Validates generated patches before testing and gatekeeper approval."""

    def __init__(
        self,
        max_files_changed: int = 10,
        enforce_team_boundaries: bool = True,
    ) -> None:
        self.max_files_changed = max_files_changed
        self.enforce_team_boundaries = enforce_team_boundaries

    def validate(
        self,
        workspace_path: str | Path,
        changed_files: list[str],
        diff_text: str,
        allowed_files: list[str] | None = None,
    ) -> PatchValidationResult:
        """Verify patch structure, file path safety, and Python/JSON syntax validity."""
        ws = Path(workspace_path).resolve()
        reasons: list[str] = []
        blocked_files: list[str] = []
        syntax_errors: dict[str, str] = {}
        checked_files: list[str] = []

        if not changed_files or not diff_text.strip():
            return PatchValidationResult(
                valid=False,
                is_empty=True,
                reasons=["Patch is empty: no files or diff hunks were generated."],
            )

        if not _has_valid_diff_structure(diff_text):
            reasons.append("Patch diff is malformed (missing unified diff headers).")

        if len(changed_files) > self.max_files_changed:
            reasons.append(
                f"Patch modifies {len(changed_files)} files, exceeding limit of {self.max_files_changed}."
            )

        normalized_allowed = (
            {_strip_dot_slash(f) for f in allowed_files}
            if allowed_files
            else None
        )

        for rel_file in changed_files:
            norm = _strip_dot_slash(rel_file)
            checked_files.append(norm)

            if norm.startswith("/") or ".." in PurePosixPath(norm).parts:
                blocked_files.append(norm)
                reasons.append(f"Path traversal or absolute path not allowed: {norm}")
                continue

            try:
                resolved = (ws / norm).resolve()
                if not resolved.is_relative_to(ws):
                    blocked_files.append(norm)
                    reasons.append(f"Modified file escapes workspace boundary: {norm}")
                    continue
            except OSError as exc:
                blocked_files.append(norm)
                reasons.append(f"Could not resolve file path '{norm}': {exc}")
                continue

            if _is_forbidden_file(norm):
                blocked_files.append(norm)
                reasons.append(f"Forbidden sensitive/environment file modified: {norm}")
                continue

            if self.enforce_team_boundaries and _is_protected_team_path(norm):
                blocked_files.append(norm)
                reasons.append(f"Protected team-owned path modified without permission: {norm}")
                continue

            if normalized_allowed is not None and norm not in normalized_allowed:
                blocked_files.append(norm)
                reasons.append(f"Modified unrelated file outside repair scope: {norm}")
                continue

            if resolved.is_file():
                if resolved.suffix == ".py":
                    try:
                        ast.parse(resolved.read_text(encoding="utf-8"), filename=norm)
                    except SyntaxError as exc:
                        err = f"Line {exc.lineno}: {exc.msg}"
                        syntax_errors[norm] = err
                        reasons.append(f"Python syntax error in '{norm}': {err}")
                elif resolved.suffix == ".json":
                    try:
                        json.loads(resolved.read_text(encoding="utf-8"))
                    except json.JSONDecodeError as exc:
                        err = f"Line {exc.lineno}: {exc.msg}"
                        syntax_errors[norm] = err
                        reasons.append(f"Invalid JSON in '{norm}': {err}")

        return PatchValidationResult(
            valid=len(reasons) == 0,
            reasons=reasons,
            checked_files=checked_files,
            blocked_files=blocked_files,
            syntax_errors=syntax_errors,
            is_empty=False,
        )


def validate_patch(
    workspace_path: str | Path,
    changed_files: list[str],
    diff_text: str,
    allowed_files: list[str] | None = None,
) -> PatchValidationResult:
    """Public Member-1 integration entrypoint for validating a generated patch."""
    return PatchValidator().validate(
        workspace_path=workspace_path,
        changed_files=changed_files,
        diff_text=diff_text,
        allowed_files=allowed_files,
    )
