from __future__ import annotations

import os
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[2]
ENV_FILE = Path(os.environ.get("QA_ENV_FILE") or (REPO_ROOT / "config" / ".env"))


def _default_path(env_key: str, fallback: Path) -> Path:
    raw = os.environ.get(env_key)
    if raw:
        return Path(raw).expanduser()
    return fallback


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "nexus-qa-api"
    app_version: str = "1.0.0"
    environment: str = "development"
    qa_host: str = "127.0.0.1"
    qa_port: int = 18090
    database_url: str = "postgresql+psycopg://nexus_qa:nexus_qa@127.0.0.1:5432/nexus_qa"
    qa_secret_key_file: Path = _default_path(
        "QA_SECRET_KEY_FILE", REPO_ROOT / ".secrets" / "qa.key"
    )
    qa_evidence_dir: Path = _default_path("QA_EVIDENCE_DIR", REPO_ROOT / "evidence")
    qa_frontend_dist_dir: Path = _default_path(
        "QA_FRONTEND_DIST_DIR", REPO_ROOT / "frontend" / "dist"
    )
    qa_max_concurrency: int = 1
    qa_run_timeout_seconds: int = 300
    qa_browser_executable: str = ""
    qa_session_cookie_name: str = "nexus_qa_session"
    qa_session_hours: int = 24
    qa_cors_origins: str = "http://127.0.0.1:5173,http://localhost:5173,http://127.0.0.1:18090"
    qa_admin_email: str = "qa-admin@nexus.local"
    qa_admin_password: str = ""
    qa_default_nexus_url: str = "http://127.0.0.1:18084"
    qa_default_nexus_email: str = ""
    qa_default_nexus_password: str = ""
    qa_default_nexus_observer_email: str = ""
    qa_default_nexus_observer_password: str = ""
    qa_default_nexus_restricted_email: str = ""
    qa_default_nexus_restricted_password: str = ""
    qa_default_nexus_sha: str = ""
    qa_default_nexus_mcp: str = ""


settings = Settings()
