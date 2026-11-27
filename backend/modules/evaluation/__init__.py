"""DeepEval-inspired Evaluation Engine package."""
from backend.modules.evaluation.evaluator import (
    evaluate_test_results,
    verify_patch_hook,
)

__all__ = ["evaluate_test_results", "verify_patch_hook"]

