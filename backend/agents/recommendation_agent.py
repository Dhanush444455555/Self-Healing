"""
Dynamic Solution Recommendation Agent for Aegis-Agent.
Reuses NVIDIA Nemotron 3.5 Lightning 30B A3B and ChromaDB RAG (verified repairs + API docs)
to synthesize a tailored repair recommendation, unified diff, side effects, alternatives,
and validation plan. Never modifies source files.
"""
from __future__ import annotations

import difflib
import json
import uuid
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from backend.llm.provider import shared_llm_provider
from backend.llm.structured_output import structured_parser
from backend.rag.rag_pipeline import rag_pipeline
from backend.schemas.models import (
    AlternativeSolution,
    ProjectIssue,
    RepairRecommendation,
)

RECOMMENDATION_SYSTEM_PROMPT = (
    "You are a principal software architect generating minimal, idiomatic code fixes. "
    "Reason about the actual source file, coding style, and root cause. "
    "Do not blindly copy retrieved patches and do not invent unrelated changes. "
    "Return ONLY valid JSON."
)

RECOMMENDATION_PROMPT_TEMPLATE = """Generate a repair recommendation for this issue and return ONLY valid JSON.

File Path: {file_path}
Issue Title: {title}
Category: {category}
Severity: {severity}
Verified Line Number: {line_number}
Root Cause: {root_cause}

Actual Source File / Snippet to Fix:
```python
{original_code}
```

Stack Trace:
{stack_trace}

Verified Historical Repairs (RAG):
{verified_repairs}

Relevant API Documentation (RAG):
{api_docs}

{alternative_context}

Return JSON with these exact keys:
{{
  "recommended_code": "The complete corrected version of the provided source snippet/file",
  "rationale": "Why this solution is recommended for this codebase and architecture",
  "side_effects": ["Possible side effects or edge cases to watch for"],
  "alternative_solutions": [
    {{
      "title": "Alternative approach title",
      "description": "How this alternative works",
      "proposed_code": "Alternative Python code snippet",
      "tradeoffs": "Tradeoffs compared to primary recommendation"
    }}
  ],
  "validation_plan": "Concrete steps/tests to verify this repair",
  "confidence_score": 0.92
}}
"""


class _LLMRecommendationPayload(BaseModel):
    recommended_code: str
    rationale: str
    side_effects: List[str] = Field(default_factory=list)
    alternative_solutions: List[AlternativeSolution] = Field(default_factory=list)
    validation_plan: str = "Run pytest and syntax checks in isolated sandbox."
    confidence_score: float = 0.85


def compute_unified_diff(file_path: str, original_code: str, recommended_code: str) -> str:
    orig_lines = original_code.splitlines(keepends=True)
    new_lines = recommended_code.splitlines(keepends=True)
    diff = difflib.unified_diff(
        orig_lines,
        new_lines,
        fromfile=f"a/{file_path}",
        tofile=f"b/{file_path}",
        lineterm="",
    )
    return "\n".join(line.rstrip("\n") for line in diff)


class RecommendationAgent:
    """Recommends repairs and alternatives using NVIDIA Nemotron + RAG without editing files."""

    async def recommend_solution(
        self,
        issue: ProjectIssue,
        full_file_source: Optional[str] = None,
        previous_recommendation: Optional[RepairRecommendation] = None,
        rejection_feedback: Optional[str] = None,
    ) -> RepairRecommendation:
        original_code = (full_file_source if full_file_source is not None else issue.original_code) or ""

        # Retrieve RAG verified repairs & API docs when live NVIDIA key is active
        rag_refs: List[str] = []
        verified_str = "None"
        api_docs_str = "None"
        if not shared_llm_provider.is_mock_mode:
            try:
                verified = rag_pipeline.retriever.retrieve_verified_repairs(
                    query=f"{issue.category} {issue.root_cause} {issue.file_path}",
                    top_k=2,
                )
                if verified:
                    verified_str = "\n".join(v.get("document", "")[:250] for v in verified)
                    rag_refs.extend(f"Verified repair: {v.get('document', '')[:160]}" for v in verified)
            except Exception:
                pass

            try:
                docs = rag_pipeline.query_docs_for_recon(issue.function_name or issue.category)
                if docs:
                    api_docs_str = "\n".join(d.get("document", "")[:200] for d in docs)
                    rag_refs.extend(f"API doc: {d.get('document', '')[:140]}" for d in docs)
            except Exception:
                pass

        alt_ctx = ""
        if previous_recommendation or rejection_feedback:
            alt_ctx = (
                "IMPORTANT - ALTERNATIVE SOLUTION REQUESTED:\n"
                f"Developer rejected the previous recommendation with feedback: {rejection_feedback or 'Use a different approach.'}\n"
                f"Previous rationale was: {previous_recommendation.rationale if previous_recommendation else 'N/A'}\n"
                "Provide a genuinely different repair strategy."
            )

        prompt = RECOMMENDATION_PROMPT_TEMPLATE.format(
            file_path=issue.file_path,
            title=issue.title,
            category=issue.category,
            severity=issue.severity,
            line_number=issue.line_number if issue.line_number is not None else "unverified",
            root_cause=issue.root_cause or issue.title,
            original_code=original_code[:4000],
            stack_trace=issue.stack_trace or "Not available",
            verified_repairs=verified_str,
            api_docs=api_docs_str,
            alternative_context=alt_ctx,
        )

        raw = await shared_llm_provider.generate(
            prompt=prompt,
            system_prompt=RECOMMENDATION_SYSTEM_PROMPT,
        )
        parsed = structured_parser.parse_json(raw, _LLMRecommendationPayload)

        if parsed and parsed.recommended_code.strip():
            rec_code = parsed.recommended_code
            diff = compute_unified_diff(issue.file_path, original_code, rec_code)
            return RepairRecommendation(
                recommendation_id=f"rec_{uuid.uuid4().hex[:8]}",
                issue_id=issue.issue_id,
                patch_id=f"patch_{uuid.uuid4().hex[:8]}",
                target_file=issue.file_path,
                original_code=original_code,
                recommended_code=rec_code,
                unified_diff=diff or f"--- a/{issue.file_path}\n+++ b/{issue.file_path}\n# No textual diff",
                rationale=parsed.rationale,
                side_effects=parsed.side_effects,
                alternative_solutions=parsed.alternative_solutions,
                validation_plan=parsed.validation_plan,
                rag_references=rag_refs,
                confidence_score=max(0.0, min(1.0, parsed.confidence_score)),
                is_mock=shared_llm_provider.is_mock_mode,
            )

        # If in mock mode or unparseable output, build an evidence-grounded structural recommendation
        return self._fallback_recommendation(
            issue=issue,
            original_code=original_code,
            rag_refs=rag_refs,
            is_alternative=bool(previous_recommendation or rejection_feedback),
            feedback=rejection_feedback,
        )

    async def generate_alternative(
        self,
        issue: ProjectIssue,
        previous_recommendation: Optional[RepairRecommendation],
        rejection_feedback: str,
        full_file_source: Optional[str] = None,
    ) -> RepairRecommendation:
        return await self.recommend_solution(
            issue=issue,
            full_file_source=full_file_source,
            previous_recommendation=previous_recommendation,
            rejection_feedback=rejection_feedback,
        )

    def _fallback_recommendation(
        self,
        issue: ProjectIssue,
        original_code: str,
        rag_refs: List[str],
        is_alternative: bool = False,
        feedback: Optional[str] = None,
    ) -> RepairRecommendation:
        """
        Evidence-grounded fallback when NVIDIA_API_KEY is not set in local environment.
        Synthesizes a minimal, syntactically valid fix derived from the actual source code.
        """
        recommended_code = original_code
        rationale = f"Guard against {issue.category} in {issue.file_path}."
        side_effects = ["Callers expecting an unhandled exception may now receive a ValueError or safe default."]

        lines = original_code.splitlines()
        # Handle division by zero if present in actual source
        if "ZeroDivisionError" in issue.category or "division by zero" in issue.root_cause.lower():
            new_lines: List[str] = []
            patched = False
            for line in lines:
                stripped = line.lstrip()
                indent = line[: len(line) - len(stripped)]
                if not patched and stripped.startswith("return ") and "/" in stripped:
                    divisor = stripped.split("/", 1)[1].strip()
                    if is_alternative:
                        new_lines.append(f"{indent}if not {divisor}:")
                        new_lines.append(f'{indent}    raise ValueError("Division by zero is not permitted")')
                        rationale = "Alternative approach: fail-fast validation raising ValueError when divisor is zero."
                    else:
                        new_lines.append(f"{indent}if {divisor} == 0:")
                        new_lines.append(f"{indent}    return 0.0")
                        rationale = "Guard against ZeroDivisionError by returning 0.0 when divisor is zero."
                    patched = True
                new_lines.append(line)
            if patched:
                recommended_code = "\n".join(new_lines)
        elif "NameError" in issue.category and issue.root_cause:
            import re
            m = re.search(r"name '([^']+)' is not defined", issue.root_cause)
            if m:
                bad = m.group(1)
                params = re.findall(r"def\s+\w+\(([^)]*)\)", original_code)
                cands = [
                    p.strip().split(":")[0].split("=")[0].strip()
                    for sig in params
                    for p in sig.split(",")
                    if p.strip()
                ]
                best = difflib.get_close_matches(bad, cands, n=1, cutoff=0.5)
                if best:
                    recommended_code = re.sub(rf"\b{re.escape(bad)}\b", best[0], original_code)
                    rationale = f"Fix undefined identifier '{bad}' to declared parameter '{best[0]}'."
        elif "KeyError" in issue.category:
            import re
            m = re.search(r"KeyError:\s*['\"]([^'\"]+)['\"]", issue.root_cause)
            if m:
                key = m.group(1)
                recommended_code = original_code.replace(f'["{key}"]', f'.get("{key}")').replace(f"['{key}']", f".get('{key}')")
                rationale = f"Use defensive dict.get('{key}') to prevent KeyError."

        if feedback and recommended_code == original_code:
            rationale = f"Alternative recommendation addressing feedback ({feedback}): {rationale}"

        diff = compute_unified_diff(issue.file_path, original_code, recommended_code)
        return RepairRecommendation(
            recommendation_id=f"rec_{uuid.uuid4().hex[:8]}",
            issue_id=issue.issue_id,
            patch_id=f"patch_{uuid.uuid4().hex[:8]}",
            target_file=issue.file_path,
            original_code=original_code,
            recommended_code=recommended_code,
            unified_diff=diff or f"--- a/{issue.file_path}\n+++ b/{issue.file_path}\n# Review required (mock mode)",
            rationale=rationale,
            side_effects=side_effects,
            alternative_solutions=[
                AlternativeSolution(
                    title="Explicit Input Validation",
                    description="Validate inputs at function boundary before computation.",
                    proposed_code="",
                    tradeoffs="Raises ValueError early instead of returning fallback values.",
                )
            ],
            validation_plan=f"Run pytest in isolated sandbox on {issue.file_path} and verify original failure no longer reproduces.",
            rag_references=rag_refs,
            confidence_score=0.75 if recommended_code != original_code else 0.45,
            is_mock=shared_llm_provider.is_mock_mode,
        )


recommendation_agent = RecommendationAgent()
