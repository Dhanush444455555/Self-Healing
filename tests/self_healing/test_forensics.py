"""Unit tests for the Forensics Engine (trace analysis, classification, root cause)."""

from __future__ import annotations

from pathlib import Path

import pytest

from backend.modules.forensics import (
    ErrorCategory,
    ErrorClassifier,
    FailureReport,
    RootCauseAnalyzer,
    TraceAnalysisResult,
    TraceAnalyzer,
    analyze_failure,
    identify_root_cause,
)


def test_trace_analyzer_extracts_frames_files_and_error(tmp_path: Path) -> None:
    app_file = tmp_path / "app" / "login.py"
    app_file.parent.mkdir(parents=True)
    app_file.write_text("def login(user):\n    return usernme\n", encoding="utf-8")

    traceback_text = (
        "Traceback (most recent call last):\n"
        f'  File "{app_file}", line 2, in login\n'
        "    return usernme\n"
        "NameError: name 'usernme' is not defined\n"
    )
    report = FailureReport(
        run_id="run_forensics_001",
        failed_component="login_service",
        error_message="name 'usernme' is not defined",
        stack_trace=traceback_text,
        logs=["ERROR component=login_service NameError in login function"],
        workspace_path=str(tmp_path),
    )

    analysis = analyze_failure(report)
    assert analysis.error_type == "NameError"
    assert analysis.failed_component == "login_service"
    assert "app/login.py" in analysis.affected_files
    assert "login" in analysis.affected_functions
    assert 2 in analysis.line_numbers
    assert len(analysis.evidence) >= 1


@pytest.mark.parametrize(
    ("error_type", "error_message", "logs", "expected_category"),
    [
        ("SyntaxError", "invalid syntax (<string>, line 3)", [], ErrorCategory.SYNTAX_ERROR),
        ("NameError", "name 'x' is not defined", [], ErrorCategory.RUNTIME_ERROR),
        ("ModuleNotFoundError", "No module named 'nonexistent_pkg'", [], ErrorCategory.IMPORT_ERROR),
        ("TypeError", "unsupported operand type(s) for +: 'int' and 'str'", [], ErrorCategory.TYPE_ERROR),
        ("TimeoutError", "upstream request timed out status=503", [], ErrorCategory.API_FAILURE),
        ("AssertionError", "assert 2 == 3", ["FAILED tests/test_math.py::test_add"], ErrorCategory.TEST_FAILURE),
        ("KeyError", "missing environment variable 'AEGIS_API_KEY' in os.environ", [], ErrorCategory.CONFIGURATION_ERROR),
        ("UnknownError", "", [], ErrorCategory.UNKNOWN_ERROR),
    ],
)
def test_error_classifier_covers_all_eight_categories(
    error_type: str,
    error_message: str,
    logs: list[str],
    expected_category: ErrorCategory,
) -> None:
    analysis = TraceAnalysisResult(
        run_id="run_cls",
        error_type=error_type,
        error_message=error_message,
        relevant_logs=logs,
    )
    result = ErrorClassifier().classify(analysis)
    assert result.category == expected_category


def test_root_cause_analyzer_returns_evidence_backed_diagnosis(tmp_path: Path) -> None:
    app_file = tmp_path / "app" / "login.py"
    app_file.parent.mkdir(parents=True)
    app_file.write_text("def login(username):\n    return usernme\n", encoding="utf-8")

    analysis = TraceAnalyzer().analyze(
        FailureReport(
            run_id="run_rc_001",
            failed_component="login_service",
            error_message="name 'usernme' is not defined",
            stack_trace=f'File "{app_file}", line 2, in login\n    return usernme\nNameError: name \'usernme\' is not defined',
            workspace_path=str(tmp_path),
        )
    )
    diagnosis = identify_root_cause(analysis, workspace_path=str(tmp_path))
    assert diagnosis.insufficient_evidence is False
    assert "usernme" in diagnosis.root_cause
    assert diagnosis.affected_file == "app/login.py"
    assert diagnosis.confidence >= 0.85
    assert any("Source line:" in ev for ev in diagnosis.evidence)


def test_root_cause_analyzer_does_not_fabricate_when_evidence_insufficient() -> None:
    analysis = TraceAnalysisResult(
        run_id="run_empty",
        failed_component="unknown_component",
        error_type="UnknownError",
        error_message="",
    )
    diagnosis = RootCauseAnalyzer().analyze(analysis)
    assert diagnosis.insufficient_evidence is True
    assert "Insufficient evidence" in diagnosis.root_cause
    assert diagnosis.confidence <= 0.35
