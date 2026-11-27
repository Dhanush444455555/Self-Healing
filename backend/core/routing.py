"""
Conditional routing logic for the LangGraph StateGraph.
"""
from typing import Dict, Any

class WorkflowRouter:
    @staticmethod
    def route_after_testing(state: Dict[str, Any]) -> str:
        """
        If all tests pass without vulnerability, advance directly to gatekeeper for promotion.
        If tests fail or vulnerabilities detected, route to forensics for root-cause diagnosis.
        """
        test_cases = state.get("test_cases", [])
        failed = [t for t in test_cases if not t.get("passed", False)]
        if failed:
            return "forensics"
        return "gatekeeper"

    @staticmethod
    def route_after_evaluation(state: Dict[str, Any]) -> str:
        """
        After regression testing & DeepEval evaluation:
        - If regression passes 100%: proceed to gatekeeper (awaits human approval).
        - If regression fails and repair_attempts < MAX_REPAIR_ATTEMPTS: loop back to repair (or forensics).
        - If repair_attempts >= MAX_REPAIR_ATTEMPTS: proceed to gatekeeper with NEEDS_REVIEW / REJECTED.
        """
        regression_results = state.get("regression_results", [])
        latest = regression_results[-1] if regression_results else {}
        verified = latest.get("verified", False)
        attempts = state.get("repair_attempts", 0)
        max_attempts = state.get("max_repair_attempts", 3)

        if verified:
            return "gatekeeper"
        elif attempts < max_attempts:
            return "repair"
        else:
            return "gatekeeper"

workflow_router = WorkflowRouter()
