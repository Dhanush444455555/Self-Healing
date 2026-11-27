"""Repair Engine module for Aegis-Agent (Member 3)."""

from backend.modules.repair.git_manager import GitManager, GitSafetyError, IsolatedWorkspace
from backend.modules.repair.patch_generator import PatchGenerator, resolve_aider_binary
from backend.modules.repair.patch_validator import PatchValidator, validate_patch
from backend.modules.repair.pipeline import SelfHealingPipeline, run_self_healing_pipeline
from backend.modules.repair.repair_engine import RepairEngine, generate_patch

__all__ = [
    "GitManager",
    "GitSafetyError",
    "IsolatedWorkspace",
    "PatchGenerator",
    "PatchValidator",
    "RepairEngine",
    "SelfHealingPipeline",
    "generate_patch",
    "resolve_aider_binary",
    "run_self_healing_pipeline",
    "validate_patch",
]
