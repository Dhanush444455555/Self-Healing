"""
Aegis-Agent Patch Manager.
Applies developer-approved patches to working copies.
Preserves original source. Full audit trail in DB.
"""
import json
import re
import shutil
import difflib
import hashlib
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional
import uuid


class PatchApplicationError(Exception):
    pass


class PatchManager:
    """
    Applies LLM-generated patches ONLY after explicit developer approval.
    Works on a 'working_copy' directory, never the original extracted source.
    """

    def create_working_copy(self, project_id: str, extracted_path: str) -> str:
        """Create a separate working copy directory for safe patch application."""
        source = Path(extracted_path)
        working = source.parent.parent / "working_copy" / project_id
        if working.exists():
            shutil.rmtree(working)
        shutil.copytree(source, working)
        return str(working)

    def apply_snippet_patch(
        self,
        working_copy_path: str,
        target_file: str,
        original_snippet: str,
        patched_snippet: str,
        unified_diff: str = "",
    ) -> Dict:
        """
        Apply a patch to the working copy only.
        Never touches the original extracted source.
        Returns result dict: success, modified_file, backup_path, diff
        """
        working_root = Path(working_copy_path)

        # Sanitize target path – prevent traversal
        clean_target = Path(target_file).as_posix().lstrip("/")
        if ".." in clean_target:
            raise PatchApplicationError(f"Unsafe target path rejected: {target_file}")

        target_path = working_root / clean_target

        # Find file if path doesn't match exactly (handle wrapper dirs)
        if not target_path.exists():
            matches = list(working_root.rglob(Path(target_file).name))
            if matches:
                target_path = matches[0]
            else:
                raise PatchApplicationError(f"Target file not found in working copy: {target_file}")

        # Ensure target is within working copy (security check)
        try:
            target_path.resolve().relative_to(working_root.resolve())
        except ValueError:
            raise PatchApplicationError("Path traversal detected in patch target")

        original_content = target_path.read_text(encoding="utf-8", errors="ignore")

        # Create backup before modifying
        backup_path = target_path.with_suffix(target_path.suffix + ".aegis_backup")
        backup_path.write_text(original_content, encoding="utf-8")

        new_content = original_content

        # Strategy 1: direct snippet replacement
        if original_snippet and original_snippet.strip() in original_content:
            new_content = original_content.replace(original_snippet.strip(), patched_snippet.strip(), 1)
        elif unified_diff:
            # Strategy 2: apply unified diff
            try:
                new_content = _apply_unified_diff(original_content, unified_diff)
            except Exception as e:
                backup_path.unlink(missing_ok=True)
                raise PatchApplicationError(f"Could not apply diff: {e}")
        else:
            backup_path.unlink(missing_ok=True)
            raise PatchApplicationError("No applicable patch strategy: original_snippet not found and no diff provided")

        target_path.write_text(new_content, encoding="utf-8")

        diff_lines = list(difflib.unified_diff(
            original_content.splitlines(keepends=True),
            new_content.splitlines(keepends=True),
            fromfile=f"a/{clean_target}",
            tofile=f"b/{clean_target}",
        ))

        return {
            "success": True,
            "modified_file": str(target_path.relative_to(working_root)).replace("\\", "/"),
            "backup_path": str(backup_path),
            "diff": diff_lines,
        }

    def list_modified_files(self, working_copy_path: str) -> List[str]:
        """List all files that were modified (have a backup with changed content)."""
        working_root = Path(working_copy_path)
        modified = []
        for backup in working_root.rglob("*.aegis_backup"):
            original = Path(str(backup)[: -len(".aegis_backup")])
            if original.exists():
                orig_hash = hashlib.md5(backup.read_bytes()).hexdigest()
                new_hash = hashlib.md5(original.read_bytes()).hexdigest()
                if orig_hash != new_hash:
                    modified.append(str(original.relative_to(working_root)).replace("\\", "/"))
        return modified

    def get_working_copy_path(self, project_id: str, extracted_path: str) -> str:
        """Return working copy path, creating it if needed."""
        source = Path(extracted_path)
        working = source.parent.parent / "working_copy" / project_id
        if not working.exists():
            return self.create_working_copy(project_id, extracted_path)
        return str(working)


def _apply_unified_diff(original: str, unified_diff: str) -> str:
    """Simple unified diff application."""
    lines = original.splitlines()
    diff_lines = unified_diff.splitlines()
    result = list(lines)
    offset = 0

    i = 0
    while i < len(diff_lines):
        line = diff_lines[i]
        hunk = re.match(r'^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@', line)
        if hunk:
            orig_start = int(hunk.group(1)) - 1 + offset
            i += 1
            removes, adds = [], []
            while i < len(diff_lines) and not diff_lines[i].startswith("@@"):
                dl = diff_lines[i]
                if dl.startswith("-"):
                    removes.append(dl[1:])
                elif dl.startswith("+"):
                    adds.append(dl[1:])
                i += 1
            if removes:
                for k in range(max(0, orig_start - 2), len(result)):
                    if result[k: k + len(removes)] == removes:
                        result[k: k + len(removes)] = adds
                        offset += len(adds) - len(removes)
                        break
            else:
                result[orig_start:orig_start] = adds
                offset += len(adds)
        else:
            i += 1

    return "\n".join(result)


patch_manager = PatchManager()
