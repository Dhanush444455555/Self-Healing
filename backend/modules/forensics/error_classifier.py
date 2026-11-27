"""Rule-based error classifier categorizing failures into standard repair classes."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from backend.modules.forensics.models import (
    ClassificationResult,
    ErrorCategory,
    TraceAnalysisResult,
)


@dataclass(frozen=True)
class _ClassificationRule:
    category: ErrorCategory
    severity: Literal["low", "medium", "high", "critical"]
    exception_names: tuple[str, ...]
    keywords: tuple[str, ...]


_RULES: tuple[_ClassificationRule, ...] = (
    _ClassificationRule(
        category=ErrorCategory.SYNTAX_ERROR,
        severity="high",
        exception_names=("SyntaxError", "IndentationError", "TabError"),
        keywords=("invalid syntax", "unexpected indent", "expected ':'", "unterminated string"),
    ),
    _ClassificationRule(
        category=ErrorCategory.IMPORT_ERROR,
        severity="high",
        exception_names=("ImportError", "ModuleNotFoundError"),
        keywords=("no module named", "cannot import name", "circular import"),
    ),
    _ClassificationRule(
        category=ErrorCategory.TYPE_ERROR,
        severity="medium",
        exception_names=("TypeError", "ValidationError"),
        keywords=("unsupported operand type", "takes ", "positional argument", "field required", "type mismatch"),
    ),
    _ClassificationRule(
        category=ErrorCategory.CONFIGURATION_ERROR,
        severity="high",
        exception_names=("ConfigurationError", "ImproperlyConfigured", "YAMLError", "JSONDecodeError"),
        keywords=(
            "missing environment variable",
            "env var",
            "api_key not set",
            "configuration error",
            "invalid config",
            "settings",
        ),
    ),
    _ClassificationRule(
        category=ErrorCategory.API_FAILURE,
        severity="high",
        exception_names=(
            "HTTPError",
            "ConnectionError",
            "TimeoutError",
            "ConnectTimeout",
            "ReadTimeout",
            "APIConnectionError",
            "RateLimitError",
            "APIStatusError",
        ),
        keywords=("status code 5", "status=5", "502 bad gateway", "503 service", "429 too many", "rate limit", "api failure"),
    ),
    _ClassificationRule(
        category=ErrorCategory.TEST_FAILURE,
        severity="medium",
        exception_names=("AssertionError", "Failed"),
        keywords=("assertionerror", "assert ", "pytest", "failed ("),
    ),
    _ClassificationRule(
        category=ErrorCategory.RUNTIME_ERROR,
        severity="high",
        exception_names=(
            "RuntimeError",
            "NameError",
            "AttributeError",
            "ValueError",
            "ZeroDivisionError",
            "IndexError",
            "KeyError",
            "FileNotFoundError",
            "RecursionError",
            "UnboundLocalError",
        ),
        keywords=("not defined", "has no attribute", "division by zero", "out of range"),
    ),
)


class ErrorClassifier:
    """Classifies trace analysis results into one of the 8 error categories."""

    def classify(self, analysis: TraceAnalysisResult) -> ClassificationResult:
        """Classify a TraceAnalysisResult deterministically using exception and log signals."""
        corpus = " ".join(
            [
                analysis.error_type,
                analysis.error_message,
                analysis.raw_traceback,
                *analysis.relevant_logs,
            ]
        ).lower()

        best_rule: _ClassificationRule | None = None
        best_score = 0.0
        best_patterns: list[str] = []

        for rule in _RULES:
            matched: list[str] = []
            score = 0.0

            if analysis.error_type in rule.exception_names:
                matched.append(f"exception:{analysis.error_type}")
                score += 0.75

            for exc_name in rule.exception_names:
                if exc_name.lower() in corpus and f"exception:{exc_name}" not in matched:
                    matched.append(f"trace:{exc_name}")
                    score += 0.45
                    break

            for kw in rule.keywords:
                if kw in corpus:
                    matched.append(f"keyword:{kw}")
                    score += 0.2

            # Disambiguate KeyError caused by missing environment/config keys.
            if (
                rule.category == ErrorCategory.CONFIGURATION_ERROR
                and analysis.error_type == "KeyError"
                and any(tok in corpus for tok in ("os.environ", "env", "config", "secret", "api_key"))
            ):
                matched.append("config_key_error")
                score += 0.75

            if score > best_score:
                best_score = score
                best_rule = rule
                best_patterns = matched

        if best_rule is None or best_score == 0.0:
            return ClassificationResult(
                category=ErrorCategory.UNKNOWN_ERROR,
                error_type=analysis.error_type or "UnknownError",
                confidence=0.25,
                matched_patterns=[],
                severity="medium",
            )

        return ClassificationResult(
            category=best_rule.category,
            error_type=analysis.error_type if analysis.error_type != "UnknownError" else best_rule.category.value,
            confidence=round(min(0.99, max(0.5, best_score)), 2),
            matched_patterns=best_patterns,
            severity=best_rule.severity,
        )


def classify_error(analysis: TraceAnalysisResult) -> ClassificationResult:
    """Classify a TraceAnalysisResult into an error category."""
    return ErrorClassifier().classify(analysis)
