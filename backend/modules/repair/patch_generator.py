"""Aider integration for minimal, scoped code patch generation."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import time
from pathlib import Path
from typing import Callable

from backend.modules.forensics.models import PatchGenerationResult, RootCauseDiagnosis
from backend.modules.repair.git_manager import GitManager
from backend.modules.repair.patch_validator import (
    _is_forbidden_file,
    _is_protected_team_path,
    _strip_dot_slash,
)


def _has_llm_credentials() -> bool:
    return any(
        bool(os.getenv(key))
        for key in (
            "OPENAI_API_KEY",
            "ANTHROPIC_API_KEY",
            "GEMINI_API_KEY",
            "OPENROUTER_API_KEY",
            "AZURE_API_KEY",
            "DEEPSEEK_API_KEY",
        )
    )


def resolve_aider_binary(explicit_binary: str | None = None, repo_root: Path | None = None) -> str | None:
    """Locate the Aider CLI binary in PATH, AIDER_BIN, or local .venv-aider."""
    candidates: list[str] = []
    if explicit_binary:
        candidates.append(explicit_binary)
    if env_bin := os.getenv("AIDER_BIN"):
        candidates.append(env_bin)
    if which_aider := shutil.which("aider"):
        candidates.append(which_aider)

    search_roots = [Path.cwd()]
    if repo_root:
        search_roots.insert(0, repo_root)
    for root in search_roots:
        for rel in (
            ".venv-aider/Scripts/aider.exe",
            ".venv-aider/bin/aider",
            ".venv/Scripts/aider.exe",
            ".venv/bin/aider",
        ):
            cand = root / rel
            if cand.is_file():
                candidates.append(str(cand))

    for candidate in candidates:
        if Path(candidate).is_file() or shutil.which(candidate):
            return candidate
    return None


def _default_mock_repair_strategy(
    workspace_path: Path,
    target_files: list[str],
    diagnosis: RootCauseDiagnosis,
) -> str:
    """Deterministic local repair strategy used ONLY in explicitly labeled mock mode.

    Handles common demo/test bugs (undefined variable typo, zero-division guard)
    so end-to-end verification can execute real edits, diffs, AST checks, and pytest
    when no external LLM API key is configured.
    """
    applied_notes: list[str] = []

    for rel in target_files:
        file_path = workspace_path / rel
        if not file_path.is_file() or file_path.suffix != ".py":
            continue
        source = file_path.read_text(encoding="utf-8")
        updated = source

        # Case 1: NameError undefined variable reference (e.g., typo like `usernme` vs `username`).
        name_match = re.search(r"name '([^']+)' is not defined", diagnosis.root_cause)
        if not name_match:
            for ev in diagnosis.evidence:
                name_match = re.search(r"name '([^']+)' is not defined", ev)
                if name_match:
                    break
        if name_match:
            bad_name = name_match.group(1)
            # Look for defined parameter/local identifiers in the same file that closely match.
            identifiers = re.findall(r"\bdef\s+\w+\(([^)]*)\)", source)
            param_names = [
                p.strip().split(":")[0].split("=")[0].strip()
                for sig in identifiers
                for p in sig.split(",")
                if p.strip()
            ]
            assigned = re.findall(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=", source, re.MULTILINE)
            candidates = list(dict.fromkeys([*param_names, *assigned]))
            best = _closest_identifier(bad_name, candidates)
            if best and best != bad_name:
                updated = re.sub(rf"\b{re.escape(bad_name)}\b", best, updated)
                applied_notes.append(f"Replaced undefined '{bad_name}' with '{best}' in {rel}")

        # Case 2: ZeroDivisionError missing empty/zero guard.
        if updated == source and (
            diagnosis.error_type == "ZeroDivisionError"
            or "division by zero" in diagnosis.root_cause.lower()
        ):
            lines = source.splitlines()
            new_lines: list[str] = []
            patched_div = False
            for line in lines:
                div_match = re.match(r"^(\s*)return\s+(.+?)\s*/\s*([A-Za-z_][A-Za-z0-9_()]*)\s*$", line)
                if div_match and not patched_div:
                    indent, numer, denom = div_match.groups()
                    new_lines.append(f"{indent}if {denom} == 0:")
                    new_lines.append(f"{indent}    return 0.0")
                    new_lines.append(f"{indent}return {numer} / {denom}")
                    patched_div = True
                    applied_notes.append(f"Added zero-divisor guard for '{denom}' in {rel}")
                else:
                    new_lines.append(line)
            if patched_div:
                updated = "\n".join(new_lines) + ("\n" if source.endswith("\n") else "")

        if updated != source:
            file_path.write_text(updated, encoding="utf-8")

    return "; ".join(applied_notes) if applied_notes else "No mock repair rule matched."


def _closest_identifier(target: str, candidates: list[str]) -> str | None:
    """Find the closest candidate identifier by simple character edit similarity."""
    if not candidates:
        return None
    best_name: str | None = None
    best_score = -1.0
    t_set = set(target)
    for cand in candidates:
        if cand == target:
            continue
        overlap = len(t_set & set(cand)) / max(1, len(t_set | set(cand)))
        len_penalty = abs(len(cand) - len(target)) * 0.1
        prefix_bonus = 0.25 if cand[:2] == target[:2] else 0.0
        score = overlap + prefix_bonus - len_penalty
        if score > best_score:
            best_score = score
            best_name = cand
    return best_name if best_score >= 0.45 else None


class PatchGenerator:
    """Generates minimal patches using Aider SDK, Aider CLI, or labeled local mock mode."""

    def __init__(
        self,
        model_name: str | None = None,
        aider_binary: str | None = None,
        timeout_seconds: int = 120,
        use_mock: bool | None = None,
        mock_patcher: Callable[[Path, list[str], RootCauseDiagnosis], str] | None = None,
    ) -> None:
        self.model_name = model_name or os.getenv("AEGIS_AIDER_MODEL", "gpt-4o-mini")
        self.aider_binary = aider_binary
        self.timeout_seconds = timeout_seconds
        self.use_mock = use_mock
        self.mock_patcher = mock_patcher or _default_mock_repair_strategy

    def _filter_allowed_targets(
        self, workspace_path: Path, files: list[str]
    ) -> list[str]:
        safe_files: list[str] = []
        for raw in files:
            norm = _strip_dot_slash(raw)
            if _is_forbidden_file(norm) or _is_protected_team_path(norm):
                continue
            candidate = (workspace_path / norm).resolve()
            if candidate.is_relative_to(workspace_path.resolve()) and candidate.is_file():
                safe_files.append(norm)
        return list(dict.fromkeys(safe_files))

    def build_repair_prompt(self, diagnosis: RootCauseDiagnosis) -> str:
        """Construct a tightly scoped repair instruction for Aider."""
        evidence_block = "\n".join(f"- {e}" for e in diagnosis.evidence[:5])
        return (
            "Fix the software bug described below with the minimal possible change.\n"
            "Do NOT modify unrelated files, secrets, or configuration credentials.\n"
            f"Error Type: {diagnosis.error_type}\n"
            f"Failed Component: {diagnosis.failed_component}\n"
            f"Root Cause: {diagnosis.root_cause}\n"
            f"Affected File: {diagnosis.affected_file or 'unknown'}\n"
            f"Affected Function: {diagnosis.affected_function or 'unknown'}\n"
            f"Evidence:\n{evidence_block}\n"
            f"Guidance: {diagnosis.suggested_fix_scope or 'Apply minimal fix to resolve failure.'}"
        )

    def build_cli_command(
        self,
        aider_bin: str,
        target_files: list[str],
        prompt: str,
    ) -> list[str]:
        """Build the non-interactive Aider CLI invocation command."""
        return [
            aider_bin,
            "--yes",
            "--no-auto-commits",
            "--no-check-update",
            "--no-pretty",
            "--model",
            self.model_name,
            "--message",
            prompt,
            *target_files,
        ]

    def generate(
        self,
        run_id: str,
        workspace_path: str | Path,
        diagnosis: RootCauseDiagnosis,
        target_files: list[str] | None = None,
        git_manager: GitManager | None = None,
    ) -> PatchGenerationResult:
        """Generate a code patch in the isolated workspace using Aider or mock mode."""
        started = time.perf_counter()
        ws = Path(workspace_path).resolve()
        gm = git_manager or GitManager(ws)

        candidate_files = target_files or diagnosis.affected_files or (
            [diagnosis.affected_file] if diagnosis.affected_file else []
        )
        safe_targets = self._filter_allowed_targets(ws, candidate_files)
        if not safe_targets:
            return PatchGenerationResult(
                run_id=run_id,
                patch_generated=False,
                mode="mock" if self.use_mock else "aider_cli",
                is_mock=bool(self.use_mock),
                error="No safe, existing target files available for repair.",
                duration_seconds=round(time.perf_counter() - started, 4),
            )

        prompt = self.build_repair_prompt(diagnosis)
        should_mock = (
            self.use_mock
            if self.use_mock is not None
            else (not _has_llm_credentials() or os.getenv("AEGIS_MOCK_MODE", "").lower() == "true")
        )

        if should_mock:
            summary = self.mock_patcher(ws, safe_targets, diagnosis)
            changed = gm.get_changed_files(ws)
            diff_text = gm.get_diff(ws)
            return PatchGenerationResult(
                run_id=run_id,
                patch_generated=bool(changed and diff_text),
                mode="mock",
                is_mock=True,
                changed_files=changed,
                diff_text=diff_text,
                summary=f"[MOCK AIDER] {summary}",
                duration_seconds=round(time.perf_counter() - started, 4),
            )

        # Prefer Aider Python SDK if directly importable in this environment.
        try:
            from aider.coders import Coder  # type: ignore[import-not-found]
            from aider.io import InputOutput  # type: ignore[import-not-found]
            from aider.models import Model  # type: ignore[import-not-found]

            abs_targets = [str(ws / f) for f in safe_targets]
            io = InputOutput(yes=True)
            model = Model(self.model_name)
            coder = Coder.create(
                main_model=model,
                fnames=abs_targets,
                io=io,
                auto_commits=False,
            )
            coder.run(prompt)
            changed = gm.get_changed_files(ws)
            diff_text = gm.get_diff(ws)
            return PatchGenerationResult(
                run_id=run_id,
                patch_generated=bool(changed and diff_text),
                mode="aider_sdk",
                is_mock=False,
                changed_files=changed,
                diff_text=diff_text,
                summary="Patch generated via Aider Python SDK.",
                duration_seconds=round(time.perf_counter() - started, 4),
            )
        except ImportError:
            pass
        except Exception as exc:
            return PatchGenerationResult(
                run_id=run_id,
                patch_generated=False,
                mode="aider_sdk",
                is_mock=False,
                error=f"Aider SDK execution failed: {exc}",
                duration_seconds=round(time.perf_counter() - started, 4),
            )

        # Fallback to supported Aider CLI subprocess.
        aider_bin = resolve_aider_binary(self.aider_binary, repo_root=ws.parent.parent)
        if not aider_bin:
            return PatchGenerationResult(
                run_id=run_id,
                patch_generated=False,
                mode="aider_cli",
                is_mock=False,
                error="Aider binary not found. Install aider-chat or enable AEGIS_MOCK_MODE=true.",
                duration_seconds=round(time.perf_counter() - started, 4),
            )

        cmd = self.build_cli_command(aider_bin, safe_targets, prompt)
        try:
            proc = subprocess.run(
                cmd,
                cwd=str(ws),
                capture_output=True,
                text=True,
                timeout=self.timeout_seconds,
                check=False,
            )
            changed = gm.get_changed_files(ws)
            diff_text = gm.get_diff(ws)
            err = None if proc.returncode == 0 else proc.stderr.strip() or proc.stdout.strip()
            return PatchGenerationResult(
                run_id=run_id,
                patch_generated=bool(changed and diff_text) and proc.returncode == 0,
                mode="aider_cli",
                is_mock=False,
                changed_files=changed,
                diff_text=diff_text,
                summary="Patch generated via Aider CLI." if proc.returncode == 0 else "Aider CLI failed.",
                command_used=cmd,
                error=err,
                duration_seconds=round(time.perf_counter() - started, 4),
            )
        except subprocess.TimeoutExpired:
            return PatchGenerationResult(
                run_id=run_id,
                patch_generated=False,
                mode="aider_cli",
                is_mock=False,
                command_used=cmd,
                error=f"Aider CLI timed out after {self.timeout_seconds}s.",
                duration_seconds=round(time.perf_counter() - started, 4),
            )
