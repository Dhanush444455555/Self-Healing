"""
State schema for the LangGraph Hallucination Detection Multi-Agent Workflow.
"""
from typing import Dict, List, Optional, Any, TypedDict

class ClaimItem(TypedDict):
    claim_id: str
    claim_text: str
    claim_type: str        # factual, numerical, tool, citation
    order_index: int
    classification: str    # SUPPORTED, CONTRADICTED, UNSUPPORTED, UNVERIFIABLE, NEEDS_REVIEW
    confidence: float
    explanation: str
    evidence_items: List[Dict[str, Any]]
    verification_status: str

class HallucinationWorkflowState(TypedDict):
    run_id: str
    prompt_id: Optional[str]
    prompt_version: int
    prompt_content: str
    reference_context: Optional[str]
    expected_answer: Optional[str]
    target_model: str

    # Execution outputs
    generated_response: Optional[str]
    execution_duration_ms: float
    execution_status: str

    # Claim extraction
    claims: List[ClaimItem]

    # Evaluation metrics
    metrics: Dict[str, Any]
    evaluation_status: str  # SUPPORTED, HALLUCINATION_DETECTED, NEEDS_REVIEW, UNVERIFIABLE
    summary: str

    # Telemetry and agent logs
    agent_logs: List[Dict[str, Any]]
    error: Optional[str]
