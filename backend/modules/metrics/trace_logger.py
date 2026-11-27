"""Langfuse v5+ observability trace logger for the self-healing workflow."""

from __future__ import annotations

import os
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Iterator

from pydantic import BaseModel, Field

from backend.modules.forensics.models import (
    EvaluationResult,
    GatekeeperResult,
    RepairResult,
    RootCauseDiagnosis,
    TraceAnalysisResult,
)


class TraceEventRecord(BaseModel):
    """Structured local representation of a logged Langfuse observation."""

    run_id: str
    step_name: str
    as_type: str = "span"
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    input_data: dict[str, Any] = Field(default_factory=dict)
    output_data: dict[str, Any] = Field(default_factory=dict)
    metadata: dict[str, Any] = Field(default_factory=dict)
    level: str = "DEFAULT"
    is_mock: bool = False


class TraceLogger:
    """Records self-healing steps, diagnoses, patches, evaluations, and scores in Langfuse."""

    def __init__(
        self,
        langfuse_client: Any | None = None,
        mock_mode: bool | None = None,
    ) -> None:
        has_creds = bool(
            os.getenv("LANGFUSE_PUBLIC_KEY") and os.getenv("LANGFUSE_SECRET_KEY")
        )
        env_mock = os.getenv("AEGIS_MOCK_MODE", "").lower() == "true"
        if mock_mode is not None:
            self.mock_mode = mock_mode
        elif langfuse_client is not None:
            self.mock_mode = False
        else:
            self.mock_mode = env_mock or not has_creds

        self._client = langfuse_client
        self._events: list[TraceEventRecord] = []
        self._scores: list[dict[str, Any]] = []

    @property
    def events(self) -> list[TraceEventRecord]:
        return list(self._events)

    @property
    def scores(self) -> list[dict[str, Any]]:
        return list(self._scores)

    def _get_client(self) -> Any | None:
        if self.mock_mode:
            return None
        if self._client is not None:
            return self._client
        try:
            from langfuse import get_client

            self._client = get_client()
            return self._client
        except Exception:
            self.mock_mode = True
            return None

    @contextmanager
    def start_run(
        self,
        run_id: str,
        workflow_name: str = "aegis_self_healing",
        metadata: dict[str, Any] | None = None,
    ) -> Iterator[str | None]:
        """Open a top-level Langfuse observation for a self-healing run."""
        client = self._get_client()
        if client is None:
            self._events.append(
                TraceEventRecord(
                    run_id=run_id,
                    step_name="self_healing_run_start",
                    as_type="chain",
                    input_data={"workflow_name": workflow_name},
                    metadata=metadata or {},
                    is_mock=True,
                )
            )
            yield f"mock-trace-{run_id}"
            return

        from langfuse import propagate_attributes

        with propagate_attributes(
            session_id=run_id,
            tags=["aegis-agent", "self-healing"],
            metadata={k: str(v) for k, v in (metadata or {}).items()},
        ):
            with client.start_as_current_observation(
                as_type="chain",
                name=workflow_name,
                input={"run_id": run_id, **(metadata or {})},
            ) as span:
                trace_id = client.get_current_trace_id()
                try:
                    yield trace_id
                finally:
                    span.update(output={"run_id": run_id, "status": "completed"})

    def log_step(
        self,
        run_id: str,
        step_name: str,
        as_type: str = "span",
        input_data: dict[str, Any] | None = None,
        output_data: dict[str, Any] | None = None,
        metadata: dict[str, Any] | None = None,
        level: str = "DEFAULT",
    ) -> TraceEventRecord:
        """Log a single step observation to Langfuse (v5 start_as_current_observation) or mock log."""
        in_payload = input_data or {}
        out_payload = output_data or {}
        meta_payload = metadata or {}

        client = self._get_client()
        if client is not None:
            try:
                with client.start_as_current_observation(
                    as_type=as_type,
                    name=step_name,
                    input=in_payload,
                    metadata=meta_payload,
                    level=level,
                ) as obs:
                    obs.update(output=out_payload)
            except Exception:
                pass

        record = TraceEventRecord(
            run_id=run_id,
            step_name=step_name,
            as_type=as_type,
            input_data=in_payload,
            output_data=out_payload,
            metadata=meta_payload,
            level=level,
            is_mock=client is None,
        )
        self._events.append(record)
        return record

    def log_forensics(
        self,
        run_id: str,
        analysis: TraceAnalysisResult,
        diagnosis: RootCauseDiagnosis,
    ) -> None:
        self.log_step(
            run_id=run_id,
            step_name="forensics_investigation",
            as_type="agent",
            input_data={
                "failed_component": analysis.failed_component,
                "error_type": analysis.error_type,
                "error_message": analysis.error_message,
            },
            output_data=diagnosis.model_dump(),
        )

    def log_repair_attempt(self, run_id: str, repair: RepairResult) -> None:
        self.log_step(
            run_id=run_id,
            step_name=f"repair_attempt_{repair.retry_count}",
            as_type="tool",
            input_data={
                "repair_branch": repair.repair_branch,
                "mode": repair.patch_result.mode,
            },
            output_data={
                "patch_generated": repair.patch_generated,
                "patch_valid": repair.patch_valid,
                "changed_files": repair.changed_files,
                "validation_reasons": repair.validation_result.reasons,
            },
            level="DEFAULT" if repair.patch_valid else "WARNING",
        )

    def log_evaluation_and_gate(
        self,
        run_id: str,
        evaluation: EvaluationResult,
        gatekeeper: GatekeeperResult,
        trace_id: str | None = None,
    ) -> None:
        self.log_step(
            run_id=run_id,
            step_name="evaluation_and_gatekeeper",
            as_type="evaluator",
            input_data=evaluation.model_dump(exclude={"test_output"}),
            output_data=gatekeeper.model_dump(),
            level="DEFAULT" if gatekeeper.decision.value == "APPROVED" else "WARNING",
        )

        score_entry = {
            "run_id": run_id,
            "name": "self_healing_evaluation_score",
            "value": evaluation.evaluation_score,
            "decision": gatekeeper.decision.value,
            "trace_id": trace_id,
            "is_mock": self.mock_mode,
        }
        self._scores.append(score_entry)

        client = self._get_client()
        if client is not None and trace_id:
            try:
                client.create_score(
                    name="self_healing_evaluation_score",
                    value=float(evaluation.evaluation_score),
                    data_type="NUMERIC",
                    trace_id=trace_id,
                    comment=f"Gatekeeper={gatekeeper.decision.value}",
                )
            except Exception:
                pass

    def flush(self) -> None:
        """Flush buffered Langfuse events cleanly at end of run."""
        client = self._get_client()
        if client is not None:
            try:
                client.flush()
            except Exception:
                pass
