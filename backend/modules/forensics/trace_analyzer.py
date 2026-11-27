"""Trace analyzer for extracting failure details from logs, stack traces, and Langfuse."""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

from backend.modules.forensics.models import FailureReport, StackFrame, TraceAnalysisResult

_TRACEBACK_FILE_RE = re.compile(
    r'File\s+"(?P<file>[^"]+)",\s+line\s+(?P<line>\d+)(?:,\s+in\s+(?P<func>[^\s]+))?'
)
_PYTEST_LOC_RE = re.compile(
    r"^(?P<file>[^\s:]+\.py):(?P<line>\d+):\s*(?:in\s+(?P<func>[^\s]+))?",
    re.MULTILINE,
)
_EXCEPTION_LINE_RE = re.compile(
    r"^(?:E\s+)?(?P<etype>[A-Za-z_][A-Za-z0-9_]*(?:Error|Exception|Failure)):\s*(?P<msg>.+)$",
    re.MULTILINE,
)
_AGENT_LOG_RE = re.compile(
    r"(?:agent|component|node|service)\s*[:=]\s*(?P<name>[A-Za-z0-9_.-]+)",
    re.IGNORECASE,
)


def _normalize_path(raw_path: str, workspace_path: str | None) -> str:
    """Normalize absolute file paths relative to workspace_path when possible."""
    cleaned = raw_path.strip().replace("\\", "/")
    if workspace_path:
        try:
            ws = Path(workspace_path).resolve()
            candidate = Path(raw_path).resolve()
            if candidate.is_relative_to(ws):
                return candidate.relative_to(ws).as_posix()
        except (OSError, ValueError):
            pass
    return cleaned


def _dedupe_preserve_order(items: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for item in items:
        if item and item not in seen:
            seen.add(item)
            result.append(item)
    return result


class TraceAnalyzer:
    """Analyzes workflow logs, stack traces, and optional Langfuse traces."""

    def __init__(self, langfuse_client: Any | None = None) -> None:
        self._langfuse_client = langfuse_client

    def _try_fetch_langfuse_context(self, trace_id: str | None) -> tuple[bool, list[str]]:
        """Attempt to enrich trace analysis from Langfuse when configured."""
        if not trace_id:
            return False, []

        has_keys = bool(
            os.getenv("LANGFUSE_PUBLIC_KEY") and os.getenv("LANGFUSE_SECRET_KEY")
        )
        if not has_keys and self._langfuse_client is None:
            return False, []

        try:
            client = self._langfuse_client
            if client is None:
                from langfuse import get_client

                client = get_client()

            if hasattr(client, "api") and hasattr(client.api, "trace"):
                trace_obj = client.api.trace.get(trace_id)
                notes = [f"Linked Langfuse trace {trace_id}"]
                trace_name = getattr(trace_obj, "name", None)
                if trace_name:
                    notes.append(f"Langfuse trace name: {trace_name}")
                return True, notes
            return True, [f"Langfuse client initialized for trace {trace_id}"]
        except Exception as exc:  # pragma: no cover - network/SDK defensive fallback
            return False, [f"Langfuse trace lookup unavailable: {exc}"]

    def analyze(self, failure: FailureReport | dict[str, Any]) -> TraceAnalysisResult:
        """Extract structured failure context from a FailureReport or dict."""
        report = (
            failure
            if isinstance(failure, FailureReport)
            else FailureReport.model_validate(failure)
        )

        combined_text = "\n".join(
            part for part in [report.stack_trace, report.error_message, *report.logs] if part
        )

        frames: list[StackFrame] = []
        affected_files: list[str] = []
        affected_functions: list[str] = []
        line_numbers: list[int] = []

        lines = combined_text.splitlines()
        for idx, line in enumerate(lines):
            match = _TRACEBACK_FILE_RE.search(line)
            if match:
                norm_file = _normalize_path(match.group("file"), report.workspace_path)
                line_num = int(match.group("line"))
                func_name = match.group("func")
                code_line = lines[idx + 1].strip() if idx + 1 < len(lines) else None
                frames.append(
                    StackFrame(
                        file_path=norm_file,
                        line_number=line_num,
                        function_name=func_name,
                        code_line=code_line,
                    )
                )
                affected_files.append(norm_file)
                if func_name:
                    affected_functions.append(func_name)
                line_numbers.append(line_num)

        for match in _PYTEST_LOC_RE.finditer(combined_text):
            norm_file = _normalize_path(match.group("file"), report.workspace_path)
            line_num = int(match.group("line"))
            func_name = match.group("func")
            affected_files.append(norm_file)
            line_numbers.append(line_num)
            if func_name:
                affected_functions.append(func_name)

        for target in report.target_files:
            affected_files.append(_normalize_path(target, report.workspace_path))

        # Prefer project files over site-packages/stdlib frames when present.
        project_files = [
            f
            for f in _dedupe_preserve_order(affected_files)
            if "site-packages" not in f and not f.startswith("<")
        ]
        final_files = project_files or _dedupe_preserve_order(affected_files)

        error_type = "UnknownError"
        error_message = report.error_message.strip()
        exc_matches = list(_EXCEPTION_LINE_RE.finditer(combined_text))
        if exc_matches:
            last_exc = exc_matches[-1]
            error_type = last_exc.group("etype")
            if not error_message:
                error_message = last_exc.group("msg").strip()
        elif "FAILED" in combined_text or "AssertionError" in combined_text:
            error_type = "AssertionError"

        failed_component = report.failed_component
        if failed_component in ("", "unknown_component"):
            comp_match = _AGENT_LOG_RE.search(combined_text)
            if comp_match:
                failed_component = comp_match.group("name")
            elif final_files:
                failed_component = Path(final_files[-1]).stem

        relevant_logs = [
            line.strip()
            for line in report.logs
            if line.strip()
            and any(
                kw in line.lower()
                for kw in ("error", "exception", "fail", "traceback", "assert", "timeout", "status=5", "status=4")
            )
        ]
        if not relevant_logs:
            relevant_logs = [line.strip() for line in report.logs[-10:] if line.strip()]

        langfuse_connected, lf_notes = self._try_fetch_langfuse_context(report.langfuse_trace_id)

        evidence: list[str] = []
        if error_type != "UnknownError" or error_message:
            loc_hint = f" in {affected_functions[-1]}" if affected_functions else ""
            evidence.append(f"{error_type}{loc_hint}: {error_message or 'observed in trace'}")
        if final_files:
            evidence.append(f"Affected file(s): {', '.join(final_files)}")
        evidence.extend(lf_notes)
        evidence.extend(relevant_logs[:3])

        return TraceAnalysisResult(
            run_id=report.run_id,
            langfuse_trace_id=report.langfuse_trace_id,
            langfuse_connected=langfuse_connected,
            failed_component=failed_component,
            error_type=error_type,
            error_message=error_message,
            stack_frames=frames,
            affected_files=final_files,
            affected_functions=_dedupe_preserve_order(affected_functions),
            line_numbers=list(dict.fromkeys(line_numbers)),
            relevant_logs=relevant_logs,
            evidence=_dedupe_preserve_order(evidence),
            raw_traceback=report.stack_trace,
        )


def analyze_failure(
    failure_report: FailureReport | dict[str, Any],
    langfuse_client: Any | None = None,
) -> TraceAnalysisResult:
    """Public Member-1 integration entrypoint for analyzing a workflow failure."""
    return TraceAnalyzer(langfuse_client=langfuse_client).analyze(failure_report)
