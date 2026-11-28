"""
LangGraph Multi-Agent Orchestrator for Hallucination Detection.
Orchestrates:
Prompt Execution -> Claim Extraction -> Evidence Retrieval ->
Hallucination Detection -> Independent Verification -> Evaluation -> MySQL Persistence
"""
import uuid
from datetime import datetime
from typing import Dict, Any, List, Optional
from langgraph.graph import StateGraph, START, END
from sqlalchemy.orm import Session

from backend.database.connection import SessionLocal
from backend.database.models import (
    HallucinationRunDB, HallucinationClaimDB, ClaimEvidenceDB, HallucinationMetricDB
)
from backend.modules.hallucination.state import HallucinationWorkflowState
from backend.modules.hallucination.agents import (
    prompt_execution_agent,
    claim_extraction_agent,
    evidence_retrieval_agent,
    hallucination_detection_agent,
    evidence_verification_agent,
    evaluation_agent
)
from backend.services.prompt_service import prompt_service


# ── Agent Node Callables ──────────────────────────────────────────────────────

async def prompt_executor_node(state: HallucinationWorkflowState) -> HallucinationWorkflowState:
    run_id = state["run_id"]
    state["agent_logs"].append({
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "agent": "PromptExecutionAgent",
        "message": f"Executing prompt with model '{state['target_model']}'"
    })

    # If already generated (e.g., provided directly in request), skip re-execution
    if not state.get("generated_response"):
        try:
            resp, duration = await prompt_execution_agent.execute(
                prompt=state["prompt_content"],
                target_model=state["target_model"],
                reference_context=state.get("reference_context")
            )
            state["generated_response"] = resp
            state["execution_duration_ms"] = duration
            state["execution_status"] = "completed"
        except Exception as e:
            state["execution_status"] = "failed"
            state["error"] = str(e)
            state["generated_response"] = f"[Execution Error: {e}]"
    else:
        state["execution_status"] = "completed"

    return state


async def claim_extractor_node(state: HallucinationWorkflowState) -> HallucinationWorkflowState:
    resp = state.get("generated_response", "")
    state["agent_logs"].append({
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "agent": "ClaimExtractionAgent",
        "message": "Extracting verifiable factual assertions from response"
    })

    claims = await claim_extraction_agent.extract_claims(
        response_text=resp,
        prompt=state["prompt_content"]
    )
    state["claims"] = claims
    state["agent_logs"].append({
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "agent": "ClaimExtractionAgent",
        "message": f"Extracted {len(claims)} atomic claims"
    })
    return state


async def evidence_retriever_node(state: HallucinationWorkflowState) -> HallucinationWorkflowState:
    state["agent_logs"].append({
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "agent": "EvidenceRetrievalAgent",
        "message": "Searching reference context, expected answer, and ChromaDB vector store"
    })

    claims_with_evidence = await evidence_retrieval_agent.retrieve_evidence(
        claims=state["claims"],
        reference_context=state.get("reference_context"),
        expected_answer=state.get("expected_answer")
    )
    state["claims"] = claims_with_evidence
    return state


async def hallucination_detector_node(state: HallucinationWorkflowState) -> HallucinationWorkflowState:
    state["agent_logs"].append({
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "agent": "HallucinationDetectionAgent",
        "message": "Evaluating factual grounding against retrieved evidence"
    })

    evaluated = await hallucination_detection_agent.evaluate_claims(
        claims=state["claims"],
        prompt=state["prompt_content"]
    )
    state["claims"] = evaluated
    return state


async def evidence_verifier_node(state: HallucinationWorkflowState) -> HallucinationWorkflowState:
    state["agent_logs"].append({
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "agent": "EvidenceVerificationAgent",
        "message": "Executing independent secondary audit for exaggerations & contradictions"
    })

    verified = await evidence_verification_agent.verify(claims=state["claims"])
    state["claims"] = verified
    return state


async def evaluator_node(state: HallucinationWorkflowState) -> HallucinationWorkflowState:
    state["agent_logs"].append({
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "agent": "EvaluationAgent",
        "message": "Calculating evidence coverage, support rate, and final determination"
    })

    metrics, status, summary = evaluation_agent.calculate_metrics(state["claims"])
    state["metrics"] = metrics
    state["evaluation_status"] = status
    state["summary"] = summary
    return state


# ── Graph Compilation ─────────────────────────────────────────────────────────

def build_hallucination_graph():
    builder = StateGraph(HallucinationWorkflowState)

    builder.add_node("prompt_executor", prompt_executor_node)
    builder.add_node("claim_extractor", claim_extractor_node)
    builder.add_node("evidence_retriever", evidence_retriever_node)
    builder.add_node("hallucination_detector", hallucination_detector_node)
    builder.add_node("evidence_verifier", evidence_verifier_node)
    builder.add_node("evaluator", evaluator_node)

    builder.add_edge(START, "prompt_executor")
    builder.add_edge("prompt_executor", "claim_extractor")
    builder.add_edge("claim_extractor", "evidence_retriever")
    builder.add_edge("evidence_retriever", "hallucination_detector")
    builder.add_edge("hallucination_detector", "evidence_verifier")
    builder.add_edge("evidence_verifier", "evaluator")
    builder.add_edge("evaluator", END)

    return builder.compile()

hallucination_graph = build_hallucination_graph()


# ── Persistence & Runner ──────────────────────────────────────────────────────

class HallucinationWorkflowRunner:
    def __init__(self):
        self.graph = hallucination_graph

    async def run(
        self,
        prompt_content: str,
        prompt_id: Optional[str] = None,
        prompt_version: int = 1,
        target_model: str = "nvidia/nemotron-3.5-lightning-30b-a3b",
        reference_context: Optional[str] = None,
        expected_answer: Optional[str] = None,
        generated_response: Optional[str] = None
    ) -> Dict[str, Any]:
        run_id = f"hrun_{uuid.uuid4().hex[:10]}"

        initial_state: HallucinationWorkflowState = {
            "run_id": run_id,
            "prompt_id": prompt_id,
            "prompt_version": prompt_version,
            "prompt_content": prompt_content,
            "reference_context": reference_context,
            "expected_answer": expected_answer,
            "target_model": target_model,
            "generated_response": generated_response,
            "execution_duration_ms": 0.0,
            "execution_status": "running",
            "claims": [],
            "metrics": {},
            "evaluation_status": "PENDING",
            "summary": "",
            "agent_logs": [],
            "error": None
        }

        # Execute LangGraph DAG
        final_state = await self.graph.ainvoke(initial_state)

        # Update prompt execution count if linked
        if prompt_id:
            prompt_service.record_execution(prompt_id)

        # Persist to Relational Database
        self._persist_run(final_state)

        return final_state

    def _persist_run(self, state: HallucinationWorkflowState):
        db: Session = SessionLocal()
        try:
            now = datetime.utcnow().isoformat() + "Z"
            run_id = state["run_id"]

            run_db = HallucinationRunDB(
                run_id=run_id,
                prompt_id=state.get("prompt_id"),
                prompt_version=state.get("prompt_version", 1),
                model_name=state["target_model"],
                prompt_content=state["prompt_content"],
                reference_context=state.get("reference_context"),
                expected_answer=state.get("expected_answer"),
                generated_response=state.get("generated_response"),
                evaluation_status=state.get("evaluation_status", "PENDING"),
                execution_status=state.get("execution_status", "completed"),
                total_duration_ms=state.get("execution_duration_ms", 0.0),
                created_at=now
            )
            db.add(run_db)

            # Add claims & evidence
            for c in state.get("claims", []):
                claim_db = HallucinationClaimDB(
                    claim_id=c["claim_id"],
                    run_id=run_id,
                    claim_text=c["claim_text"],
                    claim_type=c.get("claim_type", "factual"),
                    classification=c["classification"],
                    confidence=c.get("confidence", 0.9),
                    explanation=c.get("explanation", ""),
                    order_index=c.get("order_index", 0)
                )
                db.add(claim_db)

                for ev in c.get("evidence_items", []):
                    ev_db = ClaimEvidenceDB(
                        evidence_id=ev.get("evidence_id", f"evd_{uuid.uuid4().hex[:8]}"),
                        claim_id=c["claim_id"],
                        source=ev.get("source", "reference_context"),
                        evidence_text=ev.get("evidence_text", ""),
                        relevance=ev.get("relevance", 1.0),
                        verification_status=c.get("verification_status", "VERIFIED")
                    )
                    db.add(ev_db)

            # Add metrics
            m = state.get("metrics", {})
            metric_db = HallucinationMetricDB(
                metric_id=f"met_{uuid.uuid4().hex[:8]}",
                run_id=run_id,
                total_claims=m.get("total_claims", 0),
                supported_claims=m.get("supported_claims", 0),
                contradicted_claims=m.get("contradicted_claims", 0),
                unsupported_claims=m.get("unsupported_claims", 0),
                unverifiable_claims=m.get("unverifiable_claims", 0),
                evidence_coverage=m.get("evidence_coverage", 0.0),
                support_rate=m.get("support_rate", 0.0),
                contradiction_rate=m.get("contradiction_rate", 0.0),
                unsupported_rate=m.get("unsupported_rate", 0.0)
            )
            db.add(metric_db)

            db.commit()
        except Exception as e:
            db.rollback()
            print(f"[HallucinationWorkflow] Database persistence warning: {e}")
        finally:
            db.close()

hallucination_runner = HallucinationWorkflowRunner()
