"""
SQLAlchemy connection and session factory with MySQL support and resilient SQLite fallback.
"""
import os
from sqlalchemy import create_engine, text
from sqlalchemy.orm import declarative_base, sessionmaker, scoped_session
from backend.database.config import db_config

Base = declarative_base()

def get_engine():
    """
    Attempts to connect to MySQL if configured, otherwise falls back gracefully
    to SQLite so that tests and local machines without a running MySQL daemon never crash.
    """
    # Check if user explicitly provided a running MySQL or DATABASE_URL
    mysql_enabled = os.getenv("USE_MYSQL", "false").lower() == "true"
    
    if mysql_enabled:
        try:
            engine = create_engine(
                db_config.mysql_url,
                pool_size=db_config.POOL_SIZE,
                pool_recycle=db_config.POOL_RECYCLE,
                connect_args={"connect_timeout": 3}
            )
            # Test connection
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            print("[Database] Connected to MySQL database successfully.")
            return engine
        except Exception as e:
            print(f"[Database Warning] MySQL connection failed ({e}). Falling back to SQLite.")

    # SQLite fallback
    engine = create_engine(
        db_config.sqlite_url,
        connect_args={"check_same_thread": False},
        echo=False
    )
    return engine

engine = get_engine()
SessionLocal = scoped_session(sessionmaker(autocommit=False, autoflush=False, bind=engine))

def init_db():
    Base.metadata.create_all(bind=engine)

def get_db_status():
    """Returns runtime database health, dialect, and table registration status."""
    dialect_name = engine.dialect.name
    pool_size = getattr(engine.pool, "size", lambda: 0)()
    table_names = list(Base.metadata.tables.keys())
    return {
        "status": "connected",
        "dialect": dialect_name,
        "is_mysql": dialect_name == "mysql",
        "is_sqlite_fallback": dialect_name == "sqlite",
        "pool_size": pool_size,
        "registered_tables": table_names,
        "table_count": len(table_names)
    }
