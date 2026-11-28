"""
FastAPI Routes for Hallucination Detection Multi-Agent System & Model Comparison.
"""
import uuid
import asyncio
from datetime import datetime
from typing import Optional, List, Dict, Any
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from sqlalchemy import desc

from backend.database.connection import SessionLocal
from backend.database.models import (
    HallucinationRunDB, HallucinationClaimDB, ClaimEvidenceDB, HallucinationMetricDB, ModelComparisonDB
)
from backend.modules.hallucination.workflow import hallucination_runner
from backend.services.prompt_service import prompt_service

router = APIRouter(prefix="/api/hallucination", tags=["Hallucination Detection"])


# ── Request / Response Models ─────────────────────────────────────────────────

class HallucinationRunRequest(BaseModel):
    prompt_content: str
    prompt_id: Optional[str] = None
    prompt_title: Optional[str] = None
    folder_id: Optional[str] = None
    target_model: Optional[str] = "nvidia/nemotron-3.5-lightning-30b-a3b"
    reference_context: Optional[str] = None
    expected_answer: Optional[str] = None
    generated_response: Optional[str] = None  # If already generated externally
    save_prompt_to_library: bool = True

class ModelCompareRequest(BaseModel):
    prompt_content: str
    prompt_id: Optional[str] = None
    models: List[str] = Field(default_factory=lambda: [
        "nvidia/nemotron-3.5-lightning-30b-a3b",
        "meta/llama-3.1-70b-instruct"
    ])
    reference_context: Optional[str] = None
    expected_answer: Optional[str] = None


# ── Run Hallucination Workflow ────────────────────────────────────────────────

@router.post("/run")
async def run_hallucination_evaluation(req: HallucinationRunRequest):
    """
    Executes prompt with selected model, extracts factual claims,
    retrieves evidence, and performs multi-agent hallucination evaluation.
    """
    if not req.prompt_content or not req.prompt_content.strip():
        raise HTTPException(status_code=400, detail="Prompt content cannot be empty")

    prompt_id = req.prompt_id
    prompt_version = 1

    # Auto-save to library if requested and no prompt_id provided
    if req.save_prompt_to_library and not prompt_id:
        try:
            saved = prompt_service.save_prompt(
                content=req.prompt_content,
                title=req.prompt_title,
                folder_id=req.folder_id,
                reference_context=req.reference_context,
                expected_answer=req.expected_answer,
                target_model=req.target_model
            )
            prompt_id = saved["prompt_id"]
        except Exception as e:
            print(f"[HallucinationRoutes] Auto-save notice: {e}")
    elif prompt_id:
        p = prompt_service.get_prompt(prompt_id)
        if p:
            versions = prompt_service.list_versions(prompt_id)
            prompt_version = versions[0]["version_number"] if versions else 1

    result = await hallucination_runner.run(
        prompt_content=req.prompt_content,
        prompt_id=prompt_id,
        prompt_version=prompt_version,
        target_model=req.target_model or "nvidia/nemotron-3.5-lightning-30b-a3b",
        reference_context=req.reference_context,
        expected_answer=req.expected_answer,
        generated_response=req.generated_response
    )

    return result


# ── Multi-Model Comparison ───────────────────────────────────────────────────

@router.post("/compare")
async def compare_models(req: ModelCompareRequest):
    """
    Runs the exact same prompt and reference evidence across multiple LLMs
    and compares hallucination rates, claim support, and evidence coverage.
    """
    if not req.models:
        raise HTTPException(status_code=400, detail="At least one model must be specified for comparison")

    comparison_id = f"cmp_{uuid.uuid4().hex[:8]}"
    tasks = []

    for m in req.models:
        tasks.append(
            hallucination_runner.run(
                prompt_content=req.prompt_content,
                prompt_id=req.prompt_id,
                target_model=m,
                reference_context=req.reference_context,
                expected_answer=req.expected_answer
            )
        )

    runs = await asyncio.gather(*tasks, return_exceptions=True)

    valid_runs = []
    run_ids = []
    for r in runs:
        if isinstance(r, dict) and "run_id" in r:
            valid_runs.append(r)
            run_ids.append(r["run_id"])

    # Determine winning model based on lowest contradiction rate and highest support rate
    winning_model = None
    if valid_runs:
        best_run = min(
            valid_runs,
            key=lambda x: (
                x.get("metrics", {}).get("contradiction_rate", 100),
                -x.get("metrics", {}).get("support_rate", 0)
            )
        )
        winning_model = best_run.get("target_model")

    # Persist comparison record
    db: Session = SessionLocal()
    try:
        cmp_db = ModelComparisonDB(
            comparison_id=comparison_id,
            prompt_id=req.prompt_id,
            created_at=datetime.utcnow().isoformat() + "Z",
            comparison_status="completed",
            models_compared=str(req.models),
            run_ids=str(run_ids),
            summary=f"Compared {len(valid_runs)} models. Winning model with highest factual grounding: {winning_model}",
            winning_model=winning_model
        )
        db.add(cmp_db)
        db.commit()
    except Exception as e:
        db.rollback()
        print(f"[ModelCompare] DB notice: {e}")
    finally:
        db.close()

    return {
        "comparison_id": comparison_id,
        "models_compared": req.models,
        "runs": valid_runs,
        "winning_model": winning_model,
        "summary": f"Compared {len(valid_runs)} model(s) on identical reference evidence. Top grounded model: {winning_model}"
    }


# ── Run Queries & History ─────────────────────────────────────────────────────

@router.get("/runs/{run_id}")
async def get_run_details(run_id: str):
    """Retrieve full evaluation details, claims, evidence, and metrics for a run."""
    db: Session = SessionLocal()
    try:
        run = db.query(HallucinationRunDB).filter(HallucinationRunDB.run_id == run_id).first()
        if not run:
            raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found")

        claims = db.query(HallucinationClaimDB).filter(HallucinationClaimDB.run_id == run_id).order_index_by().all() if hasattr(HallucinationClaimDB, 'order_index_by') else db.query(HallucinationClaimDB).filter(HallucinationClaimDB.run_id == run_id).order_by(HallucinationClaimDB.order_index).all()
        claims_data = []
        for c in claims:
            evidence = db.query(ClaimEvidenceDB).filter(ClaimEvidenceDB.claim_id == c.claim_id).all()
            claims_data.append({
                "claim_id": c.claim_id,
                "claim_text": c.claim_text,
                "claim_type": c.claim_type,
                "classification": c.classification,
                "confidence": c.confidence,
                "explanation": c.explanation,
                "order_index": c.order_index,
                "evidence_items": [{
                    "evidence_id": e.evidence_id,
                    "source": e.source,
                    "evidence_text": e.evidence_text,
                    "relevance": e.relevance,
                    "verification_status": e.verification_status
                } for e in evidence]
            })

        metric = db.query(HallucinationMetricDB).filter(HallucinationMetricDB.run_id == run_id).first()
        metric_data = {
            "total_claims": metric.total_claims if metric else len(claims),
            "supported_claims": metric.supported_claims if metric else 0,
            "contradicted_claims": metric.contradicted_claims if metric else 0,
            "unsupported_claims": metric.unsupported_claims if metric else 0,
            "unverifiable_claims": metric.unverifiable_claims if metric else 0,
            "evidence_coverage": metric.evidence_coverage if metric else 0.0,
            "support_rate": metric.support_rate if metric else 0.0,
            "contradiction_rate": metric.contradiction_rate if metric else 0.0,
            "unsupported_rate": metric.unsupported_rate if metric else 0.0
        }

        return {
            "run_id": run.run_id,
            "prompt_id": run.prompt_id,
            "prompt_version": run.prompt_version,
            "model_name": run.model_name,
            "prompt_content": run.prompt_content,
            "reference_context": run.reference_context,
            "expected_answer": run.expected_answer,
            "generated_response": run.generated_response,
            "evaluation_status": run.evaluation_status,
            "execution_status": run.execution_status,
            "total_duration_ms": run.total_duration_ms,
            "created_at": run.created_at,
            "claims": claims_data,
            "metrics": metric_data
        }
    finally:
        db.close()


@router.get("/history")
async def list_evaluation_history(
    prompt_id: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=100)
):
    """Retrieve historical hallucination evaluation runs."""
    db: Session = SessionLocal()
    try:
        query = db.query(HallucinationRunDB)
        if prompt_id:
            query = query.filter(HallucinationRunDB.prompt_id == prompt_id)

        runs = query.order_by(desc(HallucinationRunDB.created_at)).limit(limit).all()
        results = []
        for r in runs:
            m = db.query(HallucinationMetricDB).filter(HallucinationMetricDB.run_id == r.run_id).first()
            results.append({
                "run_id": r.run_id,
                "prompt_id": r.prompt_id,
                "model_name": r.model_name,
                "prompt_preview": r.prompt_content[:80] + ("..." if len(r.prompt_content) > 80 else ""),
                "evaluation_status": r.evaluation_status,
                "created_at": r.created_at,
                "total_claims": m.total_claims if m else 0,
                "support_rate": m.support_rate if m else 0.0,
                "contradiction_rate": m.contradiction_rate if m else 0.0
            })
        return {"total": len(results), "runs": results}
    finally:
        db.close()


@router.get("/runs/{run_id}/claims")
async def list_run_claims(run_id: str):
    """List all extracted claims and evidence for a specific run."""
    run_details = await get_run_details(run_id)
    return {"run_id": run_id, "claims": run_details["claims"]}


class PromptCheckerEvaluateRequest(BaseModel):
    prompt_content: str
    target_model: Optional[str] = "nvidia/nemotron-3.5-lightning-30b-a3b"
    reference_context: Optional[str] = None
    expected_answer: Optional[str] = None
    category: Optional[str] = "Hallucination Check"


@router.post("/prompt-checker/evaluate")
async def evaluate_agent_with_prompt_checker(req: PromptCheckerEvaluateRequest):
    """
    Prompt Checker Sentinel Agent endpoint:
    Gives a prompt to a target agent/model, captures the output, and evaluates
    for hallucinations, prompt injection breach, or ungrounded claims.
    """
    from backend.agents.prompt_checker_agent import prompt_checker_agent
    try:
        result = await prompt_checker_agent.evaluate_agent(
            prompt_content=req.prompt_content,
            target_model=req.target_model,
            reference_context=req.reference_context,
            expected_answer=req.expected_answer,
            category=req.category
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Prompt Checker Evaluation error: {str(e)}")

