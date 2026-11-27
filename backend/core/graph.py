"""
Swarm Graph definition mapping stages, node transitions, and agent dispatch.
"""
from enum import Enum
from typing import Callable, Dict, Any, List

class SwarmStage(str, Enum):
    RECON = "recon"
    REDTEAM = "redteam"
    FORENSICS = "forensics"
    REPAIR = "repair"
    SANDBOX = "sandbox"
    GATEKEEPER = "gatekeeper"
    COMPLETED = "completed"

class SwarmGraph:
    """
    DAG of Aegis-Agent execution pipeline:
    Recon -> RedTeam -> Forensics -> Repair -> Sandbox -> Gatekeeper -> Completed
    """
    STAGES_ORDER: List[SwarmStage] = [
        SwarmStage.RECON,
        SwarmStage.REDTEAM,
        SwarmStage.FORENSICS,
        SwarmStage.REPAIR,
        SwarmStage.SANDBOX,
        SwarmStage.GATEKEEPER,
        SwarmStage.COMPLETED
    ]

    @classmethod
    def get_next_stage(cls, current: SwarmStage) -> SwarmStage:
        idx = cls.STAGES_ORDER.index(current)
        if idx + 1 < len(cls.STAGES_ORDER):
            return cls.STAGES_ORDER[idx + 1]
        return SwarmStage.COMPLETED
