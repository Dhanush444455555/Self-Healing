"""Root-cause analyzer that synthesizes forensic evidence without fabricating causes."""

from __future__ import annotations

import ast
import re
from pathlib import Path

from backend.modules.forensics.error_classifier import ErrorClassifier
from backend.modules.forensics.models import (
    ClassificationResult,
    ErrorCategory,
    RootCauseDiagnosis,
    TraceAnalysisResult,
)

_NAME_ERR_RE = re.compile(r"name '(?P<name>[^']+)' is not defined")
_ATTR_ERR_RE = re.compile(r"'(?P<obj>[^']+)' object has no attribute '(?P<attr>[^']+)'")
_MOD_ERR_RE = re.compile(r"No module named '(?P<mod>[^']+)'")
_IMPORT_NAME_RE = re.compile(r"cannot import name '(?P<name>[^']+)'")


class RootCauseAnalyzer:
    """Derives an evidence-backed root cause from trace analysis and classification."""

    def __init__(self, classifier: ErrorClassifier | None = None) -> None:
        self._classifier = classifier or ErrorClassifier()

    def _inspect_source_line(
        self,
        workspace_path: str | None,
        file_path: str | None,
        line_number: int | None,
    ) -> str | None:
        """Read the offending line and verify AST parseability if the file exists."""
        if not workspace_path or not file_path:
            return None
        candidate = Path(workspace_path) / file_path
        if not candidate.is_file():
            return None
        try:
            source = candidate.read_text(encoding="utf-8")
        except OSError:
            return None

        if line_number and 1 <= line_number <= len(source.splitlines()):
            return source.splitlines()[line_number - 1].strip()

        try:
            ast.parse(source)
        except SyntaxError as exc:
            return f"Syntax error at line {exc.lineno}: {exc.msg}"
        return None

    def _diagnose_reason(
        self,
        analysis: TraceAnalysisResult,
        classification: ClassificationResult,
    ) -> tuple[str, float, str]:
        """Map concrete trace signals to a root-cause description and confidence."""
        msg = analysis.error_message
        etype = analysis.error_type

        if m := _NAME_ERR_RE.search(msg):
            return (
                f"Invalid or undefined variable reference '{m.group('name')}'",
                0.91,
                "Fix the variable name or define it before use",
            )
        if m := _ATTR_ERR_RE.search(msg):
            return (
                f"Missing attribute '{m.group('attr')}' accessed on '{m.group('obj')}'",
                0.88,
                "Correct the attribute name or guard against None/unexpected object type",
            )
        if m := _MOD_ERR_RE.search(msg):
            return (
                f"Missing or misspelled module import '{m.group('mod')}'",
                0.9,
                "Fix the import path or add the missing dependency",
            )
        if m := _IMPORT_NAME_RE.search(msg):
            return (
                f"Symbol '{m.group('name')}' cannot be imported from target module",
                0.87,
                "Update the imported symbol name or export it in the target module",
            )
        if etype == "ZeroDivisionError" or "division by zero" in msg.lower():
            return (
                "Division by zero due to missing zero/empty guard",
                0.92,
                "Add a zero-length or zero-divisor check before dividing",
            )
        if classification.category == ErrorCategory.SYNTAX_ERROR:
            return (
                f"Invalid Python syntax: {msg or 'parse failure'}",
                0.9,
                "Fix the syntax error at the failing line",
            )
        if classification.category == ErrorCategory.TYPE_ERROR:
            return (
                f"Incompatible argument or value type: {msg or 'TypeError observed'}",
                0.84,
                "Align parameter types, signatures, or explicit type conversion",
            )
        if classification.category == ErrorCategory.CONFIGURATION_ERROR:
            return (
                f"Missing or invalid configuration value: {msg or 'configuration failure'}",
                0.82,
                "Provide safe configuration defaults or handle missing setting cleanly",
            )
        if classification.category == ErrorCategory.API_FAILURE:
            return (
                f"External API or network call failure: {msg or 'upstream request failed'}",
                0.8,
                "Add error handling, retry/backoff, or fix request payload/URL",
            )
        if classification.category == ErrorCategory.TEST_FAILURE:
            return (
                f"Incorrect logic causing test assertion failure: {msg or 'assertion mismatch'}",
                0.82,
                "Update implementation logic in the failing function to satisfy expected behavior",
            )
        if etype != "UnknownError" and msg:
            return (
                f"{etype}: {msg}",
                0.72,
                "Inspect the failing function and correct the erroneous logic",
            )
        return ("Insufficient evidence to determine root cause", 0.2, "")

    def analyze(
        self,
        analysis: TraceAnalysisResult,
        classification: ClassificationResult | None = None,
        workspace_path: str | None = None,
    ) -> RootCauseDiagnosis:
        """Produce a structured RootCauseDiagnosis with evidence and confidence."""
        cls_result = classification or self._classifier.classify(analysis)
        primary_file = analysis.affected_files[-1] if analysis.affected_files else None
        primary_func = analysis.affected_functions[-1] if analysis.affected_functions else None
        primary_line = analysis.line_numbers[-1] if analysis.line_numbers else None

        evidence = list(analysis.evidence)
        source_line = self._inspect_source_line(workspace_path, primary_file, primary_line)
        if source_line:
            evidence.append(f"Source line: {source_line}")

        has_enough_evidence = bool(
            analysis.error_message
            or analysis.stack_frames
            or analysis.relevant_logs
            or analysis.error_type != "UnknownError"
        )

        if not has_enough_evidence:
            return RootCauseDiagnosis(
                error_type=analysis.error_type,
                error_category=cls_result.category,
                failed_component=analysis.failed_component,
                root_cause="Insufficient evidence to determine root cause",
                affected_file=primary_file,
                affected_files=analysis.affected_files,
                affected_function=primary_func,
                line_number=primary_line,
                confidence=0.2,
                evidence=evidence or ["No stack trace, error message, or error logs provided"],
                insufficient_evidence=True,
                suggested_fix_scope="",
            )

        root_cause, base_confidence, fix_scope = self._diagnose_reason(analysis, cls_result)
        insufficient = root_cause.startswith("Insufficient evidence")
        if primary_file and not insufficient:
            base_confidence = min(0.98, round(base_confidence + 0.03, 2))

        return RootCauseDiagnosis(
            error_type=analysis.error_type,
            error_category=cls_result.category,
            failed_component=analysis.failed_component,
            root_cause=root_cause,
            affected_file=primary_file,
            affected_files=analysis.affected_files,
            affected_function=primary_func,
            line_number=primary_line,
            confidence=round(base_confidence, 2),
            evidence=evidence,
            insufficient_evidence=insufficient,
            suggested_fix_scope=fix_scope,
        )


def identify_root_cause(
    analysis: TraceAnalysisResult,
    classification: ClassificationResult | None = None,
    workspace_path: str | None = None,
) -> RootCauseDiagnosis:
    """Public Member-1 integration entrypoint for identifying failure root cause."""
    return RootCauseAnalyzer().analyze(
        analysis=analysis,
        classification=classification,
        workspace_path=workspace_path,
    )
