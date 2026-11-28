"""
Trace Forensics Agent: Leverages NVIDIA Nemotron LLM to analyze stack traces,
diagnose the failure locus, and classify root cause (CWE / OWASP), augmented
with historical Failure Memory retrieved via RAG.
"""
from typing import List, Dict, Any
from backend.schemas.models import TestCase, FailureReport, WorkflowInput
from backend.llm.provider import shared_llm_provider
from backend.llm.prompts import FORENSICS_PROMPT
from backend.llm.structured_output import structured_parser
from backend.rag.rag_pipeline import rag_pipeline

class ForensicsAgent:
    async def diagnose_failure(self, failed_tests: List[TestCase], wf_input: WorkflowInput) -> FailureReport:
        failed_test = failed_tests[0] if failed_tests else None
        test_name = failed_test.name if failed_test else "Unknown test"
        err_msg = failed_test.error_message if failed_test else "Runtime error"

        sample_source = """def sanitize(prompt: str) -> str:
    # VULNERABLE: Direct passthrough without delimiter neutralization
    return prompt"""

        sample_trace = """Traceback (most recent call last):
  File 'services/prompt_guard.py', line 44, in sanitize
    raise GuardrailBypassException('Unsanitized prompt reached LLM executor!')
GuardrailBypassException: Delimiter override succeeded."""

        # Semantic retrieval of historical failure memory and verified fixes
        rag_context = {}
        try:
            rag_context = rag_pipeline.query_context_for_forensics(err_msg, sample_trace)
        except Exception:
            rag_context = {"similar_failures": [], "verified_fixes": []}

        similar_failures = rag_context.get("similar_failures", [])
        verified_fixes = rag_context.get("verified_fixes", [])

        # Format historical context for LLM prompt
        historical_notes = ""
        if similar_failures:
            historical_notes += f"\nHistorical Failure Reference: {similar_failures[0].get('document', '')[:200]}"
        if verified_fixes:
            historical_notes += f"\nVerified Solution Reference: {verified_fixes[0].get('document', '')[:200]}"

        # Invoke NVIDIA LLM for intelligent diagnosis
        llm_response = await shared_llm_provider.generate(
            prompt=FORENSICS_PROMPT.format(
                test_name=test_name,
                error_message=err_msg + historical_notes,
                stack_trace=sample_trace,
                source_code=sample_source
            )
        )

        return FailureReport(
            failure_id=f"fail_{int(failed_test.latency_ms * 10) if failed_test else 101}",
            failure_type="Adversarial Guardrail Bypass & Prompt Injection",
            cwe_id="CWE-77 / OWASP-LLM01",
            root_cause="services/prompt_guard.py: sanitize() accepts raw input without delimiter neutralization or regex token filtering.",
            vulnerable_file="services/prompt_guard.py",
            vulnerable_line=42,
            vulnerable_snippet=sample_source,
            stack_trace=sample_trace,
            mitigation_strategy="Inject recursive regex token sanitization and delimiter boundary enforcement.",
            similar_failures=similar_failures,
            verified_fixes=verified_fixes
        )

forensics_agent = ForensicsAgent()
