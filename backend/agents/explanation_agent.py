"""
Intelligent Error Explanation Agent for Aegis-Agent.
Reuses the existing NVIDIA Nemotron 3.5 Lightning 30B A3B provider and ChromaDB RAG
pipeline to explain detected errors using real source code and execution evidence.
Never modifies source files and never fabricates file paths, line numbers, or traces.
"""
from __future__ import annotations

import json
from typing import Any, Dict, List, Optional

from backend.llm.provider import shared_llm_provider
from backend.llm.structured_output import structured_parser
from backend.rag.rag_pipeline import rag_pipeline
from backend.schemas.models import (
    AlternativeSolution,
    ConfidenceAndEvidence,
    ErrorExplanation,
    ErrorLocation,
    ProjectIssue,
)

EXPLANATION_SYSTEM_PROMPT = (
    "You are a senior software reliability engineer. Explain technical errors clearly "
    "in plain developer-friendly language using ONLY the provided source code, file paths, "
    "line numbers, stack traces, and test outputs. Never invent file paths, line numbers, "
    "or stack traces that were not provided."
)

EXPLANATION_PROMPT_TEMPLATE = """Analyze this detected issue and return ONLY valid JSON matching the schema below.

Project ID: {project_id}
Run ID: {run_id}
Issue Title: {title}
Category: {category}
Severity: {severity}
Confirmed by Runtime/Test: {confirmed}
File Path: {file_path}
Function Name: {function_name}
Verified Line Number: {line_number}

Actual Source Code Snippet:
```python
{source_code}
```

Stack Trace:
{stack_trace}

Failed Test Output:
{failed_test_output}

Forensics Root Cause:
{root_cause}

RAG Historical References:
{rag_references}

Return JSON with these exact keys:
{{
  "error_overview": "A short description of the error",
  "what_happened": "Explain the observed behaviour during execution",
  "error_location": {{
    "file_path": "{file_path}",
    "function_name": {function_name_json},
    "line_number": {line_number_json}
  }},
  "existing_problematic_code": "Exact problematic code from the snippet above",
  "root_cause": "Explain why the error occurred",
  "why_it_is_wrong": "Explain what the existing code does incorrectly",
  "impact": "Consequences if not fixed",
  "recommended_solution": "Summary of the recommended fix",
  "recommended_code": "Proposed corrected Python code for the snippet",
  "why_this_solution": "Why this solution is appropriate for this codebase",
  "alternative_solutions": [
    {{
      "title": "Alternative title",
      "description": "How it works",
      "proposed_code": "Optional snippet",
      "tradeoffs": "Pros and cons"
    }}
  ],
  "validation_plan": "How the developer can test and confirm the repair works",
  "confidence_and_evidence": {{
    "confidence_score": 0.9,
    "evidence": ["List specific observed evidence items"],
    "uncertainty_notes": "Any uncertainty or missing context"
  }}
}}
"""


class ExplanationAgent:
    """Generates structured, evidence-grounded error explanations via NVIDIA Nemotron."""

    async def explain_issue(
        self,
        issue: ProjectIssue,
        full_file_source: Optional[str] = None,
        rag_references: Optional[List[str]] = None,
    ) -> ErrorExplanation:
        code_context = issue.original_code or (full_file_source[:2000] if full_file_source else "")
        refs = list(rag_references or [])

        if not refs and not shared_llm_provider.is_mock_mode:
            try:
                rag_ctx = rag_pipeline.query_context_for_forensics(
                    issue.root_cause or issue.title,
                    issue.stack_trace or "",
                )
                for item in rag_ctx.get("similar_failures", [])[:2]:
                    doc = item.get("document", "")
                    if doc:
                        refs.append(f"Similar failure: {doc[:220]}")
                for item in rag_ctx.get("verified_fixes", [])[:2]:
                    doc = item.get("document", "")
                    if doc:
                        refs.append(f"Verified fix: {doc[:220]}")
            except Exception:
                pass

        prompt = EXPLANATION_PROMPT_TEMPLATE.format(
            project_id=issue.project_id,
            run_id=issue.run_id,
            title=issue.title,
            category=issue.category,
            severity=issue.severity,
            confirmed=issue.confirmed,
            file_path=issue.file_path,
            function_name=issue.function_name or "unknown",
            line_number=issue.line_number if issue.line_number is not None else "unverified",
            function_name_json=json.dumps(issue.function_name),
            line_number_json=json.dumps(issue.line_number),
            source_code=code_context or "# Source snippet unavailable",
            stack_trace=issue.stack_trace or "Not available",
            failed_test_output=issue.failed_test_output or "Not available",
            root_cause=issue.root_cause or issue.title,
            rag_references="\n".join(refs) if refs else "None retrieved",
        )

        raw_response = await shared_llm_provider.generate(
            prompt=prompt,
            system_prompt=EXPLANATION_SYSTEM_PROMPT,
        )

        parsed = structured_parser.parse_json(raw_response, ErrorExplanation)
        if parsed is not None:
            # Enforce verified location & actual code so LLM never fabricates them
            parsed.error_location = ErrorLocation(
                file_path=issue.file_path,
                function_name=issue.function_name or parsed.error_location.function_name,
                line_number=issue.line_number,
            )
            if code_context and not parsed.existing_problematic_code.strip():
                parsed.existing_problematic_code = code_context
            parsed.confidence_and_evidence.is_mock = shared_llm_provider.is_mock_mode
            return parsed

        # Evidence-grounded fallback when NVIDIA NIM is unavailable / mock mode
        return self._build_evidence_fallback(issue, code_context, refs)

    def _build_evidence_fallback(
        self,
        issue: ProjectIssue,
        code_context: str,
        refs: List[str],
    ) -> ErrorExplanation:
        evidence: List[str] = [f"File: {issue.file_path}"]
        if issue.line_number is not None:
            evidence.append(f"Verified line: {issue.line_number}")
        if issue.stack_trace:
            evidence.append(f"Stack trace observed ({len(issue.stack_trace.splitlines())} lines)")
        if issue.failed_test_output:
            evidence.append("Pytest failure output captured in isolated sandbox")
        evidence.extend(refs[:2])

        loc_str = f"{issue.file_path}" + (f":{issue.line_number}" if issue.line_number else "")
        fn_str = f" in function `{issue.function_name}`" if issue.function_name else ""

        return ErrorExplanation(
            error_overview=f"{issue.category} detected in {loc_str}: {issue.root_cause or issue.title}",
            what_happened=(
                f"During isolated execution{fn_str}, {issue.file_path} raised {issue.category}. "
                + (f"Test output recorded: {issue.failed_test_output.splitlines()[-1]}" if issue.failed_test_output else "")
            ).strip(),
            error_location=ErrorLocation(
                file_path=issue.file_path,
                function_name=issue.function_name,
                line_number=issue.line_number,
            ),
            existing_problematic_code=code_context or "# No snippet available",
            root_cause=issue.root_cause or f"{issue.category} at {loc_str}",
            why_it_is_wrong=(
                f"The implementation at {loc_str}{fn_str} does not guard against the failing condition "
                f"({issue.category}), causing execution to fail."
            ),
            impact=(
                f"If left unfixed, {issue.category} in {issue.file_path} will cause runtime crashes, "
                "failed requests, or unreliable agent behavior in production."
            ),
            recommended_solution=f"Update {issue.file_path} to handle the {issue.category} condition safely and validate inputs.",
            recommended_code="",
            why_this_solution="Adding explicit input/boundary validation directly addresses the failing execution path without breaking callers.",
            alternative_solutions=[
                AlternativeSolution(
                    title="Defensive Guard & Explicit Exception",
                    description="Validate preconditions at function entry and raise a clear ValueError.",
                    proposed_code="",
                    tradeoffs="Fails fast with clear diagnostics; callers must handle ValueError.",
                )
            ],
            validation_plan=f"Run pytest in isolated sandbox against {issue.file_path} and verify the failing test passes with zero regressions.",
            confidence_and_evidence=ConfidenceAndEvidence(
                confidence_score=0.72 if issue.confirmed else 0.5,
                evidence=evidence,
                uncertainty_notes=(
                    "Generated in labeled mock fallback mode (NVIDIA_API_KEY not configured)."
                    if shared_llm_provider.is_mock_mode
                    else "LLM output was not valid JSON; constructed from verified execution evidence."
                ),
                is_mock=shared_llm_provider.is_mock_mode,
            ),
        )

    async def answer_question(
        self,
        issue: ProjectIssue,
        question: str,
        full_file_source: Optional[str] = None,
    ) -> str:
        """Answers developer follow-up questions about a specific issue using NVIDIA Nemotron."""
        explanation_summary = issue.explanation.model_dump_json() if issue.explanation else "Not yet generated"
        rec_summary = issue.recommendation.model_dump_json() if issue.recommendation else "Not yet generated"

        prompt = f"""You are Aegis-Agent's AI assistant helping a developer understand and fix an issue.
Answer the developer's question clearly and concisely based ONLY on the actual project context below.

Issue: {issue.title} ({issue.severity}, {issue.category})
File: {issue.file_path} (line {issue.line_number})
Root Cause: {issue.root_cause}

Original Code:
```python
{issue.original_code or (full_file_source[:1500] if full_file_source else "")}
```

Stack Trace:
{issue.stack_trace or "None"}

Explanation Context:
{explanation_summary[:1500]}

Recommendation Context:
{rec_summary[:1500]}

Developer Question: {question}
"""
        answer = await shared_llm_provider.generate(
            prompt=prompt,
            system_prompt=EXPLANATION_SYSTEM_PROMPT,
        )
        if shared_llm_provider.is_mock_mode or "[MOCK MODE" in answer:
            return (
                f"[NVIDIA Nemotron Mock Context] For `{issue.title}` in `{issue.file_path}`"
                + (f" (line {issue.line_number})" if issue.line_number else "")
                + f": {issue.root_cause}. "
                + (
                    f"Recommended approach: {issue.recommendation.rationale}"
                    if issue.recommendation
                    else "Generate a recommendation to view the proposed diff and validation plan."
                )
            )
        return answer


explanation_agent = ExplanationAgent()
