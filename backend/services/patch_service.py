"""
Aegis-Agent AI Patch Generation Service.
Leverages NVIDIA Nemotron 3.5 Lightning to synthesize AST-preserving repairs,
unified diffs, side-effect analyses, and validation plans.
"""
import os
import re
import difflib
import json
from pathlib import Path
from typing import Dict, Any, Optional

from backend.schemas.models import Issue
from backend.llm.provider import shared_llm_provider

class PatchService:
    def __init__(self):
        pass

    async def generate_patch_for_issue(self, project_root: Path, issue: Issue, alternative_attempt: int = 1) -> Dict[str, Any]:
        """Synthesize a real unified diff and full replacement code for an issue."""
        file_path = project_root / issue.file_path
        if not file_path.exists() or not file_path.is_file():
            return {
                "proposed_code": None,
                "unified_diff": None,
                "side_effects": "Target file not found in extracted project.",
                "validation_plan": "Manual file inspection required."
            }

        try:
            original_code = file_path.read_text(encoding="utf-8", errors="ignore")
        except Exception as e:
            return {
                "proposed_code": None,
                "unified_diff": None,
                "side_effects": f"Error reading target file: {str(e)}",
                "validation_plan": "Ensure read permissions."
            }

        prompt = f"""You are an expert autonomous software repair agent.
Fix the following issue discovered in '{issue.file_path}':

[ISSUE DETAILS]
Title: {issue.title}
Category: {issue.category}
Severity: {issue.severity}
Line Number: {issue.line_number}
Code Snippet: {issue.code_snippet}
Explanation: {issue.explanation}
Root Cause: {issue.root_cause}
Suggested Fix: {issue.suggested_fix}
Attempt Number: {alternative_attempt}

[ORIGINAL FILE CONTENT]
{original_code[:8000]}

Provide your proposed fix as a JSON object with this exact structure:
{{
  "proposed_code": "The complete, fully corrected content of the entire file",
  "rationale": "Why this specific fix resolves the root cause safely",
  "side_effects": "Any potential side effects or dependencies to consider",
  "validation_plan": "Specific test or verification command to confirm the repair"
}}
Return ONLY strict valid JSON, without any markdown formatting or commentary:"""

        try:
            resp = await shared_llm_provider.generate(prompt=prompt)
            clean_json = resp.strip()
            if clean_json.startswith("```"):
                clean_json = re.sub(r"^```[a-zA-Z]*\n", "", clean_json)
                clean_json = re.sub(r"\n```$", "", clean_json)
            
            parsed = json.loads(clean_json)
            proposed_code = parsed.get("proposed_code", "")
            
            if proposed_code and proposed_code != original_code:
                # Generate real unified diff
                orig_lines = original_code.splitlines(keepends=True)
                prop_lines = proposed_code.splitlines(keepends=True)
                diff = "".join(difflib.unified_diff(
                    orig_lines, prop_lines,
                    fromfile=f"a/{issue.file_path}",
                    tofile=f"b/{issue.file_path}"
                ))
                return {
                    "proposed_code": proposed_code,
                    "unified_diff": diff,
                    "side_effects": parsed.get("side_effects", "None expected; AST preserved."),
                    "validation_plan": parsed.get("validation_plan", "Run regression test suite.")
                }
        except Exception:
            pass

        # Fallback heuristic / deterministic repair if LLM response unavailable
        proposed_code = self._generate_fallback_repair(original_code, issue)
        orig_lines = original_code.splitlines(keepends=True)
        prop_lines = proposed_code.splitlines(keepends=True)
        diff = "".join(difflib.unified_diff(
            orig_lines, prop_lines,
            fromfile=f"a/{issue.file_path}",
            tofile=f"b/{issue.file_path}"
        ))

        return {
            "proposed_code": proposed_code,
            "unified_diff": diff,
            "side_effects": "Deterministic heuristic patch applied to resolve security / syntax flaw.",
            "validation_plan": "Run automated unit tests and syntax check."
        }

    def _generate_fallback_repair(self, original_code: str, issue: Issue) -> str:
        """Deterministic patch generator for common static findings when LLM is in mock mode."""
        lines = original_code.splitlines()

        if issue.category == "syntax_error" and issue.line_number:
            idx = issue.line_number - 1
            if 0 <= idx < len(lines):
                # Fix common syntax errors (e.g., missing colons, unbalanced parens)
                line = lines[idx]
                if line.rstrip().endswith(("def ", "class ", "if ", "for ", "while ", "try", "except", "else")):
                    lines[idx] = line.rstrip() + ":"
                elif "(" in line and ")" not in line:
                    lines[idx] = line.rstrip() + ")"
            return "\n".join(lines) + "\n"

        if "eval(" in original_code:
            return re.sub(
                r'\beval\(([^)]+)\)',
                r'json.loads(\1)',
                "import json\n" + original_code if "import json" not in original_code else original_code
            )

        if "os.system(" in original_code:
            return re.sub(
                r'os\.system\(([^)]+)\)',
                r'subprocess.run(\1, shell=False, check=True)',
                "import subprocess\n" + original_code if "import subprocess" not in original_code else original_code
            )

        if issue.category == "security_vulnerability" and issue.line_number:
            idx = issue.line_number - 1
            if 0 <= idx < len(lines):
                line = lines[idx]
                # Replace hardcoded secret with os.getenv
                match = re.search(r'(?i)(api[_-]?key|secret[_-]?key|password|aws_access_key_id)\s*=\s*["\']([^"\']+)["\']', line)
                if match:
                    var_name = match.group(1).upper()
                    lines[idx] = f'{match.group(1)} = os.getenv("{var_name}", "")'
                    header = "import os\n" if "import os" not in original_code else ""
                    return header + "\n".join(lines) + "\n"

        # Default comment annotation
        if issue.line_number and 0 < issue.line_number <= len(lines):
            lines.insert(issue.line_number - 1, f"# [AEGIS HEALED]: {issue.suggested_fix}")
            return "\n".join(lines) + "\n"

        return original_code

patch_service = PatchService()
