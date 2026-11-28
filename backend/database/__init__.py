"""
Database Package for Aegis-Agent.
"""
from backend.database.connection import SessionLocal, init_db, engine, Base
from backend.database.config import db_config
from backend.database.models import (
    WorkflowRun, ExecutionTraceDB, FailureDB, TestResultDB,
    PatchHistoryDB, RepairAttemptDB, GatekeeperDecisionDB
)
from backend.database.crud import crud
from backend.database.repository import db_repository

__all__ = [
    "SessionLocal",
    "init_db",
    "engine",
    "Base",
    "db_config",
    "WorkflowRun",
    "ExecutionTraceDB",
    "FailureDB",
    "TestResultDB",
    "PatchHistoryDB",
    "RepairAttemptDB",
    "GatekeeperDecisionDB",
    "crud",
    "db_repository"
]
