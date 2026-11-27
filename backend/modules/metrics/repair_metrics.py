"""Structured metrics tracker for the self-healing pipeline."""

from __future__ import annotations

from threading import Lock
from typing import Any

from pydantic import BaseModel, Field

from backend.modules.forensics.models import GateDecision, SelfHealingRunResult


class RepairMetricsSnapshot(BaseModel):
    """Serializable metrics summary for backend APIs and frontend dashboards."""

    total_repair_attempts: int = 0
    successful_repairs: int = 0
    failed_repairs: int = 0
    rejected_patches: int = 0
    needs_review_count: int = 0
    average_repair_duration_seconds: float = 0.0
    total_retries: int = 0
    regression_test_pass_rate: float = 0.0
    repair_success_rate: float = 0.0
    recent_runs: list[dict[str, Any]] = Field(default_factory=list)


class RepairMetricsTracker:
    """Thread-safe accumulator for self-healing operational metrics."""

    def __init__(self, max_history: int = 50) -> None:
        self._lock = Lock()
        self._max_history = max_history
        self._total_attempts = 0
        self._successful_repairs = 0
        self._failed_repairs = 0
        self._rejected_patches = 0
        self._needs_review_count = 0
        self._total_duration_seconds = 0.0
        self._total_retries = 0
        self._tests_passed_count = 0
        self._recent_runs: list[dict[str, Any]] = []

    def record(self, result: SelfHealingRunResult) -> RepairMetricsSnapshot:
        """Record the outcome of one completed self-healing run."""
        with self._lock:
            self._total_attempts += 1
            self._total_duration_seconds += max(0.0, result.duration_seconds)
            self._total_retries += max(0, result.retry_count - 1)

            if result.tests_passed:
                self._tests_passed_count += 1

            if result.gatekeeper_decision == GateDecision.APPROVED:
                self._successful_repairs += 1
            elif result.gatekeeper_decision == GateDecision.NEEDS_REVIEW:
                self._needs_review_count += 1
                self._failed_repairs += 1
            else:
                self._rejected_patches += 1
                self._failed_repairs += 1

            self._recent_runs.append(
                {
                    "run_id": result.run_id,
                    "status": result.status.value,
                    "error_type": result.error_type,
                    "tests_passed": result.tests_passed,
                    "evaluation_score": result.evaluation_score,
                    "retry_count": result.retry_count,
                    "duration_seconds": result.duration_seconds,
                    "is_mock": result.is_mock,
                }
            )
            if len(self._recent_runs) > self._max_history:
                self._recent_runs = self._recent_runs[-self._max_history :]

            return self._build_snapshot_unlocked()

    def snapshot(self) -> RepairMetricsSnapshot:
        """Return a consistent snapshot of all tracked repair metrics."""
        with self._lock:
            return self._build_snapshot_unlocked()

    def _build_snapshot_unlocked(self) -> RepairMetricsSnapshot:
        total = self._total_attempts
        avg_duration = round(self._total_duration_seconds / total, 4) if total else 0.0
        test_pass_rate = round(self._tests_passed_count / total, 4) if total else 0.0
        success_rate = round(self._successful_repairs / total, 4) if total else 0.0

        return RepairMetricsSnapshot(
            total_repair_attempts=total,
            successful_repairs=self._successful_repairs,
            failed_repairs=self._failed_repairs,
            rejected_patches=self._rejected_patches,
            needs_review_count=self._needs_review_count,
            average_repair_duration_seconds=avg_duration,
            total_retries=self._total_retries,
            regression_test_pass_rate=test_pass_rate,
            repair_success_rate=success_rate,
            recent_runs=list(self._recent_runs),
        )


_DEFAULT_TRACKER = RepairMetricsTracker()


def record_repair_metrics(
    result: SelfHealingRunResult,
    tracker: RepairMetricsTracker | None = None,
) -> RepairMetricsSnapshot:
    """Public Member-1 integration entrypoint for recording self-healing run metrics."""
    active_tracker = tracker or _DEFAULT_TRACKER
    return active_tracker.record(result)


def get_repair_metrics(tracker: RepairMetricsTracker | None = None) -> RepairMetricsSnapshot:
    """Return the current structured repair metrics snapshot."""
    return (tracker or _DEFAULT_TRACKER).snapshot()
