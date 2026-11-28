"""
Document loaders for source files, error logs, API documentation, and repair histories.
"""
from typing import Dict, Any, List
from pathlib import Path
from backend.rag.exceptions import DocumentLoadingError

class DocumentLoader:
    @staticmethod
    def format_failure_document(
        error_message: str,
        stack_trace: str,
        error_type: str,
        source_file: str = "",
        root_cause: str = ""
    ) -> str:
        """Constructs rich text representation for failure embedding."""
        parts = [
            f"ERROR_TYPE: {error_type}",
            f"ERROR_MESSAGE: {error_message}",
            f"SOURCE_FILE: {source_file}",
            f"ROOT_CAUSE: {root_cause}",
            f"STACK_TRACE:\n{stack_trace}"
        ]
        return "\n".join(parts)

    @staticmethod
    def format_repair_document(
        error_message: str,
        patch_diff: str,
        repair_description: str,
        source_file: str = "",
        test_summary: str = ""
    ) -> str:
        """Constructs rich text representation for verified repair memory."""
        parts = [
            f"RESOLVED_ERROR: {error_message}",
            f"TARGET_FILE: {source_file}",
            f"REPAIR_STRATEGY: {repair_description}",
            f"VERIFIED_TEST_OUTCOME: {test_summary}",
            f"UNIFIED_DIFF:\n{patch_diff}"
        ]
        return "\n".join(parts)

    @staticmethod
    def load_api_documentation(file_path: str) -> str:
        """Reads markdown or text API documentation."""
        p = Path(file_path)
        if not p.exists():
            raise DocumentLoadingError(f"Documentation file '{file_path}' does not exist.")
        try:
            return p.read_text(encoding="utf-8")
        except Exception as e:
            raise DocumentLoadingError(f"Failed to read '{file_path}': {str(e)}")

document_loader = DocumentLoader()
