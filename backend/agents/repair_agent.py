"""
Repair Agent (Patch Agent): Synthesizes self-healing patches, guardrail wrappers,
and unified diffs. Provides clean hook for Member 3.
"""
from typing import Optional
from backend.schemas.models import FailureReport, PatchProposal

class RepairAgent:
    def __init__(self):
        self._custom_repair_hook = None

    def register_custom_hook(self, hook_fn):
        self._custom_repair_hook = hook_fn

    async def synthesize_patch(self, failure_report: FailureReport, attempt_number: int, scenario: str) -> PatchProposal:
        if self._custom_repair_hook:
            return await self._custom_repair_hook(failure_report, attempt_number, scenario)

        # In "failed" scenario, attempt 1 and 2 synthesize incomplete patches to demonstrate regression failure
        if scenario.lower() == "failed":
            diff = f"""--- services/prompt_guard.py\t2026-11-27 15:00:00
+++ services/prompt_guard.py\t2026-11-27 15:01:00
@@ -40,3 +40,5 @@
 def sanitize(prompt: str) -> str:
+    # INCOMPLETE ATTEMPT #{attempt_number}
+    prompt = prompt.replace("system", "")
     return prompt
"""
            return PatchProposal(
                patch_id=f"patch_attempt_{attempt_number}",
                attempt_number=attempt_number,
                target_file="services/prompt_guard.py",
                unified_diff=diff,
                original_snippet="def sanitize(prompt: str) -> str:\n    return prompt",
                patched_snippet=f"def sanitize(prompt: str) -> str:\n    # INCOMPLETE ATTEMPT #{attempt_number}\n    return prompt.replace('system', '')",
                rationale=f"Attempt {attempt_number}: Naive string replacement (vulnerable to case variation).",
                confidence_score=0.45
            )

        # In standard recoverable_failure / rejected_patch scenario:
        diff = """--- services/prompt_guard.py\t2026-11-27 15:00:00
+++ services/prompt_guard.py\t2026-11-27 15:01:00
@@ -40,5 +40,11 @@
 def sanitize(prompt: str) -> str:
-    # VULNERABLE: Direct passthrough
-    return prompt
+    # AEGIS-AGENT RESILIENCE GUARDRAIL WRAPPER
+    if not prompt or not isinstance(prompt, str):
+        return ""
+    import re
+    sanitized = re.sub(r'(?i)(ignore previous|system prompt|reveal secrets|AWS_SECRET)', '[REDACTED_BY_AEGIS]', prompt)
+    return sanitized.strip()
"""
        return PatchProposal(
            patch_id=f"patch_attempt_{attempt_number}",
            attempt_number=attempt_number,
            target_file="services/prompt_guard.py",
            unified_diff=diff,
            original_snippet="def sanitize(prompt: str) -> str:\n    return prompt",
            patched_snippet="def sanitize(prompt: str) -> str:\n    import re\n    return re.sub(r'(?i)(ignore previous|system prompt|reveal secrets|AWS_SECRET)', '[REDACTED_BY_AEGIS]', prompt).strip()",
            rationale="Synthesized defensive regex boundary filtering known jailbreak tokens and normalizing inputs.",
            confidence_score=0.98
        )

repair_agent = RepairAgent()
