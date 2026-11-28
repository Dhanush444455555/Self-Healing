"""
Shared LangGraph Workflow State.
Matches requirement 6:
- run_id, project_path, initial_failure, test_results, security_results,
  root_cause, repair_plan, generated_patch, sandbox_results, evaluation_results,
  approval_status, retry_count, workflow_status, error_messages.
"""
from typing import TypedDict, List, Dict, Any, Optional

class AegisWorkflowState(TypedDict):
    run_id: str
    scenario: str
    project_id: Optional[str]
    project_path: Optional[str]
    status: str
    current_stage: str
    workflow_input: Dict[str, Any]
    recon_result: Optional[Dict[str, Any]]
    test_cases: List[Dict[str, Any]]
    security_results: List[Dict[str, Any]]
    failure_report: Optional[Dict[str, Any]]
    project_issues: List[Dict[str, Any]]
    explanations: List[Dict[str, Any]]
    recommendations: List[Dict[str, Any]]
    approval_decisions: Dict[str, Any]
    patch_proposals: List[Dict[str, Any]]
    sandbox_results: Optional[Dict[str, Any]]
    regression_results: List[Dict[str, Any]]
    evaluation_results: Optional[Dict[str, Any]]
    release_decision: Optional[Dict[str, Any]]
    repair_attempts: int
    max_repair_attempts: int
    metrics: Dict[str, Any]
    traces: List[Dict[str, Any]]
    logs: List[Dict[str, Any]]
    error_messages: List[str]
