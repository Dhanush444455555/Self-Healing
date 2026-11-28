"""
MySQL & SQLite Database Configuration for Aegis-Agent.
"""
import os
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent.parent

class DBConfig(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="allow")

    # MySQL connection settings
    MYSQL_HOST: str = os.getenv("MYSQL_HOST", "localhost")
    MYSQL_PORT: int = int(os.getenv("MYSQL_PORT", "3306"))
    MYSQL_USER: str = os.getenv("MYSQL_USER", "root")
    MYSQL_PASSWORD: str = os.getenv("MYSQL_PASSWORD", "")
    MYSQL_DATABASE: str = os.getenv("MYSQL_DATABASE", "aegis_agent")

    # SQLite fallback path
    SQLITE_PATH: str = os.getenv("SQLITE_PATH", str(BASE_DIR / "backend" / "aegis.db"))
    POOL_SIZE: int = 10
    POOL_RECYCLE: int = 3600
    AUTO_FALLBACK_SQLITE: bool = True

    @property
    def mysql_url(self) -> str:
        pwd = f":{self.MYSQL_PASSWORD}" if self.MYSQL_PASSWORD else ""
        return f"mysql+pymysql://{self.MYSQL_USER}{pwd}@{self.MYSQL_HOST}:{self.MYSQL_PORT}/{self.MYSQL_DATABASE}"

    @property
    def sqlite_url(self) -> str:
        return f"sqlite:///{self.SQLITE_PATH}"

db_config = DBConfig()
