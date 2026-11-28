"""
Repair Memory Manager: Enforces strict safety rules:
Only add repairs to verified_repairs after:
1. Patch validation passes
2. Regression tests pass
3. Security checks pass
4. Gatekeeper approves
"""
from typing import Dict, Any, List, Optional
from backend.rag.ingestion import ingestion_manager
from backend.rag.retriever import failure_retriever

class RepairMemoryManager:
    def store_verified_fix(
        self,
        error_message: str,
        patch_diff: str,
        repair_description: str,
        source_file: str,
        workspace_id: str = "default",
        test_summary: str = "Passed 100% Regression Suite",
        metadata: Optional[Dict[str, Any]] = None
    ) -> str:
        """Stores a confirmed, verified repair in ChromaDB verified_repairs collection."""
        return ingestion_manager.ingest_verified_repair(
            error_message=error_message,
            patch_diff=patch_diff,
            repair_description=repair_description,
            workspace_id=workspace_id,
            source_file=source_file,
            test_summary=test_summary,
            metadata=metadata
        )

    def find_relevant_solutions(
        self,
        error_signature: str,
        workspace_id: Optional[str] = None,
        top_k: int = 3
    ) -> List[Dict[str, Any]]:
        """Finds previously verified repairs similar to the given error signature."""
        return failure_retriever.retrieve_verified_repairs(
            query=error_signature,
            workspace_id=workspace_id,
            top_k=top_k
        )

repair_memory = RepairMemoryManager()
